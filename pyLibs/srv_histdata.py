#this is going to be a class to get the historical data
import pandas as pd
from datetime import  datetime,timedelta
import importlib 
import srv_breeze as sb
importlib.reload(sb)
import numpy as np
import io
import base64
# Define the module-level function to create an instance of clsOpenPos

class clsHistData:

    def __init__(self):
        pass
    def updateDailyColmns(self, df):
        # Ensure all numeric fields are numeric
        df['open'] = pd.to_numeric(df['open'], errors='coerce')
        df['high'] = pd.to_numeric(df['high'], errors='coerce')
        df['low'] = pd.to_numeric(df['low'], errors='coerce')
        df['close'] = pd.to_numeric(df['close'], errors='coerce')
        
        # Rename and format columns
        df.rename(columns={
            'datetime': 'Date',
            'stock_code': 'ic'
        }, inplace=True)
        
        df['Date'] = pd.to_datetime(df['Date']).dt.strftime('%d-%b-%y')
        df['ic'] = df['ic'].str.lower()
        
        df.drop(columns=['exchange_code', 'product_type', 'expiry_date', 'right', 'strike_price', 'open_interest', 'count'], errors='ignore', inplace=True)

        # Add 'pl' column based on the previous day's close
        

        # Add new columns
        df['m20'] = df['close'].rolling(window=20).mean()
        df['m50'] = df['close'].rolling(window=50).mean()

        # Calculate RSI
        delta = df['close'].diff()
        gain = delta.where(delta > 0, 0).rolling(window=14).mean()
        loss = -delta.where(delta < 0, 0).rolling(window=14).mean()
        rs = gain / loss
        df['Rsi'] = 100 - (100 / (1 + rs))

        # Calculate Bollinger Bands
        df['Bb-mid'] = df['close'].rolling(window=20).mean()
        df['Bb-upper'] = df['Bb-mid'] + 2 * df['close'].rolling(window=20).std()
        df['Bb-lower'] = df['Bb-mid'] - 2 * df['close'].rolling(window=20).std()

        # Add Candle column
        # Calculate percentage change
        df['pl'] = ((df['close'] - df['close'].shift(1)) / df['close'].shift(1)) * 100
        

        # Create the Candle column with conditions
        df['Candle'] = np.where(
            df['pl'].abs() < 1,
            'neutral',
            np.where(
                df['pl'] > 0,
                df['pl'].map(lambda x: f"Bullish"),
                df['pl'].map(lambda x: f"Bearish")
            )
        )

        # Drop helper column if not needed
        

        # Round numeric columns
        numeric_columns = ['open', 'high', 'low', 'close', 'm20', 'm50', 'Rsi', 'Bb-mid', 'Bb-upper', 'Bb-lower', 'pl']
        df[numeric_columns] = df[numeric_columns].round(2)

        return df


    
    def getHistDataCash(self, d_param):
        """
        Fetch historical data based on the given parameters and manipulate the DataFrame
        to return the desired data for the specified interval.
        """
        print(d_param)
        success, data = sb.getHistQuotes(mode="Disk", d_param=d_param)
        if success:
            print("Historical data fetched successfully:")
            #print(data)
            df = pd.DataFrame(data["Success"])
            
            # Ensure the datetime column is in datetime format
            df['datetime'] = pd.to_datetime(df['datetime'])
            df=self.updateDailyColmns(df)
            
            # Resample the data based on the interval
            #interval = d_param.get('intv')  # Extract interval from d_param
            #resampled_df = self.resample_data(df, interval)
            
            #print(resampled_df[['datetime', 'close', 'volume']])

            return True, df
        else:
            print("Failed to fetch historical data:")
            return False, data

    def reSampleV2(self,df,intv):

        df['Date'] = pd.to_datetime(df['Date'], format='%d-%b-%y')
        df = df.sort_values('Date')

        # Add week start date (Monday) as a grouping key
        df['week_start'] = df['Date'] - pd.to_timedelta(df['Date'].dt.weekday, unit='D')

        # Group by week_start and calculate OHLCV
        weekly_df = df.groupby('week_start').agg(
            open=('close', lambda x: x.iloc[0]),
            close=('close', lambda x: x.iloc[-1]),
            high=('close', 'max'),
            low=('close', 'min'),
            volume=('volume', 'sum')
        ).reset_index()

        # Optional: Format week_start for display
        weekly_df['week_start'] = weekly_df['week_start'].dt.strftime('%d-%b-%y')
        resampled_df = weekly_df.rename(columns={'week_start': 'Date'})
        return resampled_df
    def resample_data(self, df, interval):
        """
        Resample the DataFrame based on the specified interval.
        """
        df['Date'] = pd.to_datetime(df['Date'])
        print(df.info())
        

        exit(1)
        if interval == "1week":
            # Resample to weekly data
            df['week'] = df['Date'].dt.to_period('W').apply(lambda r: r.start_time)
            resampled_df = df.groupby('week').agg({
                'close': ['first', 'last', 'max', 'min'],
                'volume': 'sum'
            }).reset_index()
            resampled_df.columns = ['week', 'open', 'close', 'high', 'low', 'volume']
            #resampled_df.rename(columns={'week': 'date'}, inplace=True)
        elif interval == "1month":
            # Resample to monthly data
            df['month'] = df['datetime'].dt.to_period('M').apply(lambda r: r.start_time)
            resampled_df = df.groupby('month').agg({
                'close': ['first', 'last', 'max', 'min'],
                'volume': 'sum'
            }).reset_index()
            resampled_df.columns = ['month', 'open', 'close', 'high', 'low', 'volume']
            resampled_df.rename(columns={'month': 'datetime'}, inplace=True)
        elif interval == "1second":
            # No resampling needed for 1-second data
            resampled_df = df
        elif interval == "1minute":
            resampled_df = df.resample('1T', on='datetime').agg({
                'close': 'last',
                'volume': 'sum'
            }).reset_index()
        elif interval == "5minute":
            resampled_df = df.resample('5T', on='datetime').agg({
                'close': 'last',
                'volume': 'sum'
            }).reset_index()
        elif interval == "30minute":
            resampled_df = df.resample('30T', on='datetime').agg({
                'close': 'last',
                'volume': 'sum'
            }).reset_index()
        elif interval == "1day":
            resampled_df = df.resample('1D', on='datetime').agg({
                'close': 'last',
                'volume': 'sum'
            }).reset_index()
        else:
            raise ValueError(f"Unsupported interval: {interval}")
        
        return resampled_df

    # return the portfolio positions in a dataframe with key fields


    def getChart(self,df):
        import matplotlib.pyplot as plt

        # Generate a chart
        plt.figure(figsize=(10, 6))
        plt.plot(df['Date'], df['close'], label='Close Price', color='blue')
        plt.plot(df['Date'], df['m20'], label='20-day Moving Avg', color='orange')
        plt.plot(df['Date'], df['m50'], label='50-day Moving Avg', color='green')
        plt.fill_between(df['Date'], df['Bb-upper'], df['Bb-lower'], color='gray', alpha=0.2, label='Bollinger Bands')
        plt.title(f"Historical Data Chart for {df['ic'].iloc[0]}")
        plt.xlabel("Date")
        plt.ylabel("Price")
        plt.legend()
        plt.grid()

        # Save the chart to a BytesIO object
        buf = io.BytesIO()
        plt.savefig(buf, format='png')
        buf.seek(0)
        plt.close()

        # Encode the chart as a base64 string
        chart_base64 = base64.b64encode(buf.getvalue()).decode('utf-8')
        buf.close()

        # Embed the chart in an HTML <img> tag
        chart_html = f'<img src="data:image/png;base64,{chart_base64}" alt="Historical Data Chart">'
        return chart_html
    
    def getHistTable(self, df, table_id, table_class):
        # Start building HTML
        html = f'''
        <style>
            table.{table_class} {{
                border-collapse: collapse;
                width: 100%;
                font-family: Arial, sans-serif;
                box-shadow: 0px 0px 10px rgba(0,0,0,0.1);
            }}
            table.{table_class} th {{
                background-color: #f2f2f2;
                text-align: left;
                padding: 8px;
                box-shadow: inset 0 -1px 0 #ccc;
            }}
            table.{table_class} td {{
                padding: 8px;
                border-top: 1px solid #ddd;
            }}
            .text-right {{
                text-align: right;
            }}
            .pl-positive {{
                color: green;
                font-weight: bold;
            }}
            .pl-negative {{
                color: red;
                font-weight: bold;
            }}
        </style>
        <table id="{table_id}" class="{table_class}" border="1">
        '''

        columns = df.columns.tolist()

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
                
                # Check if numeric (int or float)
                if isinstance(value, (int, float)):
                    text_class = "text-right"
                    
                    # Special formatting for 'pl' column
                    if column.lower() == "pl":
                        if value > 0:
                            text_class += " pl-positive"
                        elif value < 0:
                            text_class += " pl-negative"
                    
                    html += f'    <td class="{text_class}">{value:,.2f}</td>\n'
                else:
                    html += f"    <td>{value}</td>\n"
            html += "  </tr>\n"

        html += "</table>"
        chart_html = self.getChart(df)
        print("hi-0", datetime.now())
        return  chart_html + "<br>" + html


    
    def getHistDataCashhtml(self,ic,intv):
        # Determine from_date and to_date based on intv
        to_date = datetime.now()
        api_intv=""
        if intv == "1day":
            api_intv = "1day"  # this is parameter API understands
            from_date = (to_date - timedelta(days=365)).strftime('%Y-%m-%d')
        elif intv == "1week":
            api_intv = "1day"  # this is parameter API understands
            from_date = (to_date - timedelta(weeks=5 * 52)).strftime('%Y-%m-%d')
        elif intv == "1month":
            api_intv = "1day"  # this is parameter API understands
            from_date = (to_date - timedelta(weeks=10 * 52)).strftime('%Y-%m-%d')
        elif intv == "1hour":
            api_intv = "30minute"  # this is parameter API understands
            from_date = (to_date - timedelta(days=180)).strftime('%Y-%m-%d')
        elif intv == "30min":
            api_intv = "30minute"  # this is parameter API understands
            intv = "30minute"  # this is parameter API understands
            from_date = (to_date - timedelta(days=90)).strftime('%Y-%m-%d')
        elif intv == "15min":
            api_intv = "5minute"  # this is parameter API understands
            from_date = (to_date - timedelta(days=30)).strftime('%Y-%m-%d')
        elif intv == "5min":
            api_intv = "5minute"  # this is parameter API understands
            intv = "5minute"  # this is parameter API understands
            from_date = (to_date - timedelta(weeks=2)).strftime('%Y-%m-%d')
        elif intv == "1min":
            api_intv = "1minute"  # this is parameter API understands
            from_date = (to_date - timedelta(weeks=1)).strftime('%Y-%m-%d')
        else:
            raise ValueError(f"Invalid interval: {intv}")
        
        to_date = to_date.strftime('%Y-%m-%d')
        
        try:
            print("getHistDatahtml enter",datetime.now())

            d_param = {'stock_code': f'{ic}','exchange_code': 'NSE','product_type': 'cash','from_date': f'{from_date}',
               'to_date': f'{to_date}','interval': f'{api_intv}','strike_price': '','right': '', 'expiry_date': '','intv': f'{intv}'}   
            res,df=self.getHistDataCash(d_param)
            df.to_csv("out.csv",index=False)
            if res:
                print(df)
                tbl=getHistTable=self.getHistTable(df,"myTable","my-table")
                return True,tbl
            else:
                print("Failed to fetch historical data")
                return False, df                
        except Exception as e:
            print(f"Error in getHistDataCashhtml: {e}")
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
    # d_param = {'stock_code': 'RELIND','product_type': 'options','expiry_date': '2025-04-24',
    #             'from_date': '2024-04-01','to_date': '2025-04-09','interval': '1day',
    #             'strike_price': '1200','right': 'put','exchange_code': 'NFO'
    # }
    clshd=clsHistData()
    success, tbl = clshd.getHistDataCashhtml( "NIFTY", "1day")  
    # Add the HTML table to an HTML document and write it to a file
    html_document = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Historical Data Table</title>
    </head>
    <body>
        {tbl}
    </body>
    </html>
    """

    with open("out.html", "w", encoding="utf-8") as file:
        file.write(html_document)
    print(tbl)
