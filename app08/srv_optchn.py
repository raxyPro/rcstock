#this is going to be a class to get the option chain data using the breezze api
import pandas as pd
import os
import pickle
from datetime import  datetime,timedelta
import importlib 
import srv_breeze as sb
importlib.reload(sb)
import numpy as np

# Define the module-level function to create an instance of clsOpenPos
def get_option_chain_instance():
    return clsOptionChain()

class clsOptionChain:

    def __init__(self):
        pass

    def getAllExpOC(self):
        exp_dates = ['14-Aug-2025', '21-Aug-2025','28-Aug-2025', '24-Sep-2025']
        
    def getOptionChain(self, ic, exp_dt, zero_d=True):
        
        # zero_d whether the strike price is zero decimal or 2 decimal
        lot = 75 #eventually read from database
    
        data_source = "Disk" # "Disk" or ""
        ic=ic.upper()  # Ensure the instrument code is uppercase
        # Get cash quote
        res, d = sb.getCashQuotes(data_source,ic)
        print(d)
        
        cash_price = float(d['Success'][0]['ltp'])
        print("Cash Price:", cash_price)

        # Get option chain
        res, call_data = sb.getOptionChain(data_source, ic, exp_dt, "call")
        cdf = pd.DataFrame(call_data['Success'])

        res, put_data = sb.getOptionChain(data_source, ic, exp_dt, "put")
        pdf = pd.DataFrame(put_data['Success'])

        # Assign column names
        cols = [
            'exg', 'prd', 'stock', 'expiry', 'opt', 'strike', 'ltp', 'ltt', 'bbp', 'bbq',
            'bop', 'boq', 'opn', 'hgh', 'low', 'pcls', 'pchg', 'uc', 'lc', 'tqt', 'spot',
            'ltq', 'oi', 'chg_oi', 't_buy', 't_sel'
        ]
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
        return cdf,pdf


    # return the portfolio positions in a dataframe with key fields


    def getOCTable(self,df,table_id, table_class):
        #return table for dataframe
        print(df)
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


    
    def getOChtml(self,ic,exp):
        try:
            print("getOCRaw enter",datetime.now())
            
            cf,pf=self.getOptionChain(ic,exp)
            tblc=self.getOCTable(cf, table_id="tbl_oc_call", table_class="my-table")
            tblp=self.getOCTable(pf, table_id="tbl_oc_put", table_class="my-table")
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
            return True, navigation_links + tblc_with_back_to_top + tblp_with_back_to_top
            print("getOCRaw exit",datetime.now())   
        except Exception as e:
            print(f"Error in getOChtml: {e}")
            return False, e

    def new_method(self, row):
        exg = row['exg']
        prd = row['prd']
        stock = row['ic']
        exp = row['exp']
        right = row['uc']
        stk_pr = row['lc']
        act = row['t_buy']
        qqty = row['t_sel']
        avg = row['tqt']
        ltp = row['ltq']
        pl = row['pl']
        lot = row['lot']
        cash= row['cash']
        prem= row['prem']
        otyp= row['otyp']
        return exp,exg,prd,stock,right,stk_pr,act,qqty,avg,ltp,pl,lot,cash,prem,otyp
            
    def getTestHTML(self):
        html="<table id='myTable' class='my-table' border='1'>\n"
        return html   
    
if __name__=="__main__":
    oc=clsOptionChain()
    
    try:
        html=oc.getOChtml("NIFTY","21-Aug-2025")
        print(html)
    except Exception as e:
        print(f"Error: {e}")
        html = f"<p>Error: {e}</p>"

    
    pass


