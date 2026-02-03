#this is going to be a class to get the option chain data using the breezze api
import pandas as pd
import os
import pickle
from datetime import  datetime,timedelta
import importlib 
import srv_ic_breeze as sb
importlib.reload(sb)
import numpy as np

# Define the module-level function to create an instance of clsOpenPos
def get_option_chain_instance():
    return clsOptionChain()

class clsOptionChain:
    
    def __init__(self):
        self.cdf = pd.DataFrame()
        self.pdf = pd.DataFrame()
        self.call_dict={}
        self.put_dict={}

    def _safe_float(self, value):
        try:
            if value is None or value == "":
                return None
            return float(value)
        except Exception:
            return None

    def _safe_int(self, value):
        try:
            if value is None or value == "":
                return None
            return int(float(value))
        except Exception:
            return None

    def _map_breeze_row(self, row):
        # Map Breeze option-chain row into generic shape
        return {
            "exchange": row.get("exchange_code"),
            "product": row.get("product_type"),
            "stock": row.get("stock_code"),
            "expiry": row.get("expiry_date"),
            "right": row.get("right"),
            "strike": self._safe_float(row.get("strike_price")),
            "ltp": self._safe_float(row.get("ltp")),
            "ltt": row.get("ltt") or None,
            "bid": self._safe_float(row.get("best_bid_price")),
            "bid_qty": self._safe_int(row.get("best_bid_quantity")),
            "ask": self._safe_float(row.get("best_offer_price")),
            "ask_qty": self._safe_int(row.get("best_offer_quantity")),
            "open": self._safe_float(row.get("open")),
            "high": self._safe_float(row.get("high")),
            "low": self._safe_float(row.get("low")),
            "prev_close": self._safe_float(row.get("previous_close")),
            "change_pct": self._safe_float(row.get("ltp_percent_change")),
            "upper_circuit": self._safe_float(row.get("upper_circuit")),
            "lower_circuit": self._safe_float(row.get("lower_circuit")),
            "volume": self._safe_int(row.get("total_quantity_traded")),
            "spot": self._safe_float(row.get("spot_price")),
            "oi": self._safe_int(row.get("open_interest") or row.get("oi")),
            "chg_oi": self._safe_int(row.get("change_in_open_interest") or row.get("chg_oi")),
            "ltq": self._safe_int(row.get("ltq")),
        }

    def build_generic_option_chain(self, call_dict, put_dict, ic, expdt, source="breeze"):
        if isinstance(call_dict, dict):
            calls = call_dict.get("Success") or []
        else:
            calls = []
        if isinstance(put_dict, dict):
            puts = put_dict.get("Success") or []
        else:
            puts = []

        chain = {}
        for row in calls:
            mapped = self._map_breeze_row(row)
            strike = mapped.get("strike")
            if strike is None:
                continue
            entry = chain.setdefault(strike, {"strike": strike, "call": None, "put": None})
            entry["call"] = mapped

        for row in puts:
            mapped = self._map_breeze_row(row)
            strike = mapped.get("strike")
            if strike is None:
                continue
            entry = chain.setdefault(strike, {"strike": strike, "call": None, "put": None})
            entry["put"] = mapped

        rows = [chain[k] for k in sorted(chain.keys())]
        spot = None
        if calls:
            spot = calls[0].get("spot_price")
        elif puts:
            spot = puts[0].get("spot_price")

        return {
            "meta": {
                "source": source,
                "stock": ic,
                "expiry": expdt,
                "spot": self._safe_float(spot),
                "call_count": len(calls),
                "put_count": len(puts),
            },
            "rows": rows,
        }
        
    def fetchOptionChain(self, ic, exp_dt, zero_d=True):
        
        # zero_d whether the strike price is zero decimal or 2 decimal
        lot = 75 #eventually read from database
    
        ic=ic.upper()  # Ensure the instrument code is uppercase
        if isinstance(exp_dt, str):
            exp_dt = exp_dt.strip()
            if exp_dt and "T" not in exp_dt:
                exp_parsed = pd.to_datetime(exp_dt, dayfirst=True, errors='coerce')
                if not pd.isna(exp_parsed):
                    exp_dt = exp_parsed.strftime("%Y-%m-%d")
        # Get cash quote
        d = sb.getCashQuotes(ic)
        #print(d)
        
        cash_price = float(d['Success'][0]['ltp'])
        #print("Cash Price:", cash_price)

        # Get option chain
        cols = [
            'exg', 'prd', 'stock', 'expiry', 'opt', 'strike', 'ltp', 'ltt', 'bbp', 'bbq',
            'bop', 'boq', 'opn', 'hgh', 'low', 'pcls', 'pchg', 'uc', 'lc', 'tqt', 'spot',
            'ltq', 'oi', 'chg_oi', 't_buy', 't_sel'
        ]

        call_data = sb.getOptionChain(ic, exp_dt, "call")
        self.call_dict=call_data
        cdf = pd.DataFrame(call_data.get('Success', []))

        put_data = sb.getOptionChain(ic, exp_dt, "put")
        self.put_dict=put_data
        pdf = pd.DataFrame(put_data.get('Success', []))

        if cdf.empty:
            cdf = pd.DataFrame(columns=cols)
        if pdf.empty:
            pdf = pd.DataFrame(columns=cols)
        cdf.columns = cols
        pdf.columns = cols

        # Drop unused columns
        drop_cols = ['prd', 'exg', 'uc', 'lc', 't_buy', 't_sel', 'tqt', 'ltq']
        cdf.drop(drop_cols, axis=1, inplace=True)
        pdf.drop(drop_cols, axis=1, inplace=True)

        # Keep only rows with valid ltt
        cdf = cdf[cdf['ltt'] != ""]
        pdf = pdf[pdf['ltt'] != ""]

        # Add derived data
        cdf['lot'] = lot
        pdf['lot'] = lot
        cdf['cash'] = cash_price
        pdf['cash'] = cash_price

        # Ensure numeric conversion
        numeric_cols = ['ltp', 'strike', 'bbp', 'bbq', 'bop']
        for col in numeric_cols:
            cdf[col] = pd.to_numeric(cdf[col], errors='coerce')
            pdf[col] = pd.to_numeric(pdf[col], errors='coerce')

        # Format strike based on flag
        cdf['strike'] = cdf['strike'].round(0 if zero_d else 2)
        pdf['strike'] = pdf['strike'].round(0 if zero_d else 2)

        # Premium calculation
        cdf['prem'] = (cdf['ltp'] * cdf['lot']).round(2)
        pdf['prem'] = (pdf['ltp'] * pdf['lot']).round(2)

        # Option Type
        cdf['otyp'] = np.where(cdf['strike'] < cdf['cash'], 'ITM',
                            np.where(cdf['strike'] == cdf['cash'], 'ATM', 'OTM'))
        pdf['otyp'] = np.where(pdf['strike'] < pdf['cash'], 'ITM',
                            np.where(pdf['strike'] == pdf['cash'], 'ATM', 'OTM'))

        # Convert expiry to datetime and calculate d_e
        today = pd.Timestamp.now().normalize()
        cdf['expiry'] = pd.to_datetime(cdf['expiry'], errors='coerce')
        pdf['expiry'] = pd.to_datetime(pdf['expiry'], errors='coerce')
        cdf['d_e'] = (cdf['expiry'] - today).dt.days
        pdf['d_e'] = (pdf['expiry'] - today).dt.days

        # Remove expired
        cdf.loc[cdf['d_e'] <= 0, 'd_e'] = np.nan
        pdf.loc[pdf['d_e'] <= 0, 'd_e'] = np.nan

        # Premium per day
        cdf['ppd'] = (cdf['prem'] / cdf['d_e']).round(2)
        pdf['ppd'] = (pdf['prem'] / pdf['d_e']).round(2)

        # Format fields
        cdf['expiry'] = cdf['expiry'].dt.strftime('%d-%b-%y')
        pdf['expiry'] = pdf['expiry'].dt.strftime('%d-%b-%y')
        cdf['stock'] = cdf['stock'].str.lower()
        pdf['stock'] = pdf['stock'].str.lower()

        # Format ltt: ddmmmyy hh:mm:ss
        def fmt_ltt(series):
            return pd.to_datetime(series, errors='coerce').dt.strftime('%d%b %H:%M')

        cdf['ltt'] = fmt_ltt(cdf['ltt'])
        pdf['ltt'] = fmt_ltt(pdf['ltt'])

        # Round display fields
        for col in ['ltp', 'bbp', 'bbq', 'bop', 'cash', 'prem', 'ppd']:
            cdf[col] = cdf[col].round(2)
            pdf[col] = pdf[col].round(2)

        cdf['d_e'] = cdf['d_e'].astype('Int64')  # Keep NaN while showing as integer
        pdf['d_e'] = pdf['d_e'].astype('Int64')

        # Final structure
        # Convert OTM to lowercase
        cdf['otyp'] = cdf['otyp'].str.lower()
        pdf['otyp'] = pdf['otyp'].str.lower()

        # Calculate % of price away from cash price
        cdf['dis'] = ((cdf['strike'] - cdf['cash']) / cdf['cash'] * 100).round(2)
        pdf['dis'] = ((pdf['strike'] - pdf['cash']) / pdf['cash'] * 100).round(2)

        self.cdf = cdf
        self.pdf = pdf

    # return the portfolio positions in a dataframe with key fields


    def getOCTable(self,df,table_id, table_class):
        #return table for dataframe
        #print(df)
        html = f'<table id="{table_id}" class="{table_class}" border="1">\n'
        
        columns = ['stock', 'expiry', 'opt', 'strike', 'ltp', 'ltt', 'bbp', 'bbq', 'bop', 'oi', 'lot', 'cash', 'prem', 'otyp','dis','d_e', 'ppd'] 

        # Add table headers
        html += "  <tr>\n"

        for header in columns:
            html += f"    <th>{header}</th>\n"
        html += "  </tr>\n"
        
        # Add table rows
        for _, row in df.iterrows():
            html += "  <tr>\n"
            for column in columns:
                value = row[column] if column in row else ""
                html += f"    <td>{value}</td>\n"
            html += "  </tr>\n"


        # Close the table
        html += "</table>"
        #with open("test.html", "w", encoding="utf-8") as file:
        #    file.write(html)
        print("hi-0",datetime.now())
        return html


    
    def getOChtml(self):
        try:
            print("getOCRaw enter",datetime.now())


            tblc=self.getOCTable(self.cdf, table_id="tbl_oc_call", table_class="my-table")
            tblp=self.getOCTable(self.pdf, table_id="tbl_oc_put", table_class="my-table")
            # Create navigation links at the top
            navigation_links = """
            <div>
                <a href="#tbl_oc_call">Go to Call Table</a> | 
                <a href="#tbl_oc_put">Go to Put Table</a>
            </div>
            <br>
            """

            # Add "Back to Top" links above each table
            tblc_with_back_to_top = f"""
            <a id="tbl_oc_call"></a>
            <h2>Call Option Chain</h2>
            {tblc}
            <br>
            <a href="#top">Back to Top</a>
            <br>
            """

            tblp_with_back_to_top = f"""
            <a id="tbl_oc_put"></a>
            <h2>Put Option Chain</h2>
            {tblp}
            <br>
            <a href="#top">Back to Top</a>
            <br>
            """

            # Combine everything into the final HTML
            return navigation_links + tblc_with_back_to_top + tblp_with_back_to_top
            print("getOCRaw exit",datetime.now())   
        except Exception as e:
            print(f"Error in getOChtml: {e}")
            return e

            
    def getTestHTML(self):
        html="<table id='myTable' class='my-table' border='1'>\n"
        return html   
    
if __name__=="__main__":
    oc=clsOptionChain()
    oc.fetchOptionChain("NIFTY","21-Aug-2025")
    print("hi how r u")
    res,html=oc.getOChtml()
    print("html how  r  u",html)
