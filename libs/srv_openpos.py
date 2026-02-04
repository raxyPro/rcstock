import pandas as pd
import os
import pickle
from datetime import  datetime,timedelta
import importlib 
import app08.srv_ic_breeze as sb
importlib.reload(sb)
# Define the module-level function to create an instance of clsOpenPos
def get_open_pos_instance():
    return clsOpenPos()

class clsOpenPos:

    def __init__(self):
        pass

    def getOpenPosition(self):
        try:
            print("getOpenPosition enter",datetime.now())
            res,pp = sb.getPFPos("Disk")
            print("getOpenPosition exit",datetime.now())   
            df2 = pd.DataFrame(pp['Success'])
            #print(df2)
            if len(df2) > 0:
                return True, df2
            else:
                return False,pd.DataFrame()
        except Exception as e:
            print(f"Error in getOpenPosition: {e}")
            return False, pd.DataFrame()
        
            

    # return the portfolio positions in a dataframe with key fields
    def getSaveOP2DB(self):
        res,df2=self.getOpenPosition()
        print(df2.columns)
        df2['strike_price'] = pd.to_numeric(df2['strike_price'], errors='coerce').fillna(0)
        df2['quantity'] = df2['quantity'].astype(float)
        df2['average_price'] = df2['average_price'].astype(float)
        df2['ltp'] = df2['ltp'].astype(float)
        df2['pl'] = (df2['ltp'] - df2['average_price']) * df2['quantity']
        df2.loc[df2['action'] == 'Sell', 'pl'] *= -1
        cols = ['exchange_code', 'product_type', 'stock_code', 'expiry_date', 'right', 'strike_price', 'action', 'quantity',
                'average_price', 'ltp', 'pl']
        df2 = df2[cols].copy()
        ncols = ['exg', 'prd', 'stock', 'exp', 'right_type', 'stk_pr', 'act', 'qqty', 'avg', 'ltp', 'pl']
        df2.columns = ncols
        #save the dataframe to database

        df2['exp'] = pd.to_datetime(df2['exp'], errors='coerce').dt.date  # Convert to DATE
        df2['stk_pr'] = pd.to_numeric(df2['stk_pr'], errors='coerce')
        df2['qqty'] = pd.to_numeric(df2['qqty'], errors='coerce')
        df2['avg'] = pd.to_numeric(df2['avg'], errors='coerce')
        df2['ltp'] = pd.to_numeric(df2['ltp'], errors='coerce')
        df2['pl'] = pd.to_numeric(df2['pl'], errors='coerce')
        
        import pystock_conf as pc
        import importlib
        importlib.reload(pc)

        engine = pc.GetSQALCon('Local')
        print(engine)

        table_name = 'portfolio_positions'
        from sqlalchemy import text

        with engine.begin() as conn:
            # Delete existing records
            conn.execute(text(f"DELETE FROM {table_name}"))
            print("hi-1")
            # Insert new data
            df2.to_sql(name=table_name, con=conn, if_exists='append', index=False)
            print("hi-2")

        #print(df2)
        
        return len(df2), df2

    def getPFHtml(self):
        # Start the table with an ID and class
        print("hi-0",datetime.now())
        l,df2=self.getPFdf22()
        print("hi-0",datetime.now())
        table_id="myTable"
        table_class="my-table"

        html = f'<table id="{table_id}" class="{table_class}" border="1">\n'
        
        # Add table headers
        html += "  <tr>\n"
        for column in df2.columns:
            html += f"    <th>{column}</th>\n"
        html += "  </tr>\n"
        
        # Add table rows
        for _, row in df2.iterrows():
            html += "  <tr>\n"

            # Extract each column into variables
            exg = row['exg']
            prd = row['prd']
            stock = row['stock']
            exp = row['exp']
            right = row['right_type']
            stk_pr = row['stk_pr']
            act = row['act']
            qqty = row['qqty']
            avg = row['avg']
            ltp = row['ltp']
            pl = row['pl']

            # Add each column as a hyperlink (example: wrapping in <a> tags)
            html += f"    <td>{exg}</td>\n"
            html += f"    <td>{prd}</td>\n"
            html += f"    <td>{stock}\n"
            html += f"    <td>{exp}\n"
            html += f"    <td>{right}\n"
            html += f"    <td style='text-align:right;'>{stk_pr:,.2f}</td>\n"
            html += f"    <td>{act}</td>\n"
            html += f"    <td style='text-align:right;'>{qqty:,.2f}</td>\n"
            html += f"    <td style='text-align:right;'>{avg:,.2f}</td>\n"
            html += f"    <td style='text-align:right;'>{ltp:,.2f}</td>\n"
            html += f"    <td style='text-align:right;'>{pl:,.2f}</td>\n"
            html += "  </tr>\n"

        # Close the table
        html += "</table>"
        #with open("test.html", "w", encoding="utf-8") as file:
        #    file.write(html)
        print("hi-0",datetime.now())
        return html

    def getTestHTML(self):
        html="<table id='myTable' class='my-table' border='1'>\n"
        return html   
if __name__=="__main__":
    op=clsOpenPos()
    try:
        html=op.getPFHtml()
        print(html)
    except Exception as e:
        print(f"Error: {e}")
        html = f"<p>Error: {e}</p>"

    
    pass


