#this is the main file for the BreezeDaily service
#the plan is to execute this file on daily internal to get the data from the broker and store it in the database
#this file will also be used to get the data from the database and send it to the client
#the API will be called and the data will be stored in the database the data will not be exploded into
#columns but the entire output will eb stored in database

#the data will be stored in the database in the following format
#id - auto increment
#api - the name of the API
#parameter - the parameters passed to API in json format
#data - the data from the API - the data returned by api will be in dictionary format
#date - the date on which the data was fetched
#time - the time at which the data was fetched

import json
import pandas as pd
import numpy as np
import srv_breeze as sb
import srv_breeze2 as sb2
import srv_Util as sutil
from datetime import datetime
import pystock_conf as pc

now = datetime.now()
#print(now.strftime("%Y-%m-%d %H:%M:%S"))

#sb.genSaveBreezeKey('icRax',"50967453")
#exit(1)
def getEQHist():
    import srv_histdata as hd
    ohd = hd.clsHistData()
    ic='RELIND'
    intv="1day"
    f_d = (now.replace(year=now.year - 20)).strftime("%d-%b-%y")
    t_d = now.strftime("%d-%b-%y")
    print(f_d,t_d)
    d_param = {'stock_code': f'{ic}','exchange_code': 'NSE','product_type': 'cash','from_date': f'{f_d}',
        'to_date': f'{t_d}','interval': f'{intv}','strike_price': '','right': '', 'expiry_date': '','intv': f'{intv}'}   
    res,d=sb.getHistQuotes("Disk",d_param)
    df = pd.DataFrame(d["Success"])
    
    df = ohd.updateDailyColmns(df)
    
    f=sb.getFileDir()  + f"hist day {ic}_{intv}.csv"
    df.to_csv(f, index=False)
    print(df.columns)
    df1,remk=backtest(df)
    f=sb.getFileDir()  + f"backtest 1 50-200 sma long only for {ic}_{intv}.csv"
    df1.to_csv(f, index=False)

    #print(df.head(5))
    #df=ohd.reSampleV2(df, "1week")

    #f=sb.getFileDir()  + f"hist week {ic}_{intv}.csv"
    #df.to_csv(f, index=False)

def backtest(df):
    import pandas as pd

    # Make sure 'Date' is datetime and sort the DataFrame
    df['Date'] = pd.to_datetime(df['Date'], format='%d-%b-%y')  # Adjust format if needed
    df = df.sort_values('Date').reset_index(drop=True)

    # Assume m200 is calculated. If not, you can calculate it like this:
    if 'm200' not in df.columns:
        df['m200'] = df['close'].rolling(window=200).mean()

    # Initialize new columns
    df['trade'] = ''  # Will store 'Buy' and 'Close'
    in_trade = False
    entry_price = 0
    entry_date = None

    # Store trades for summary
    trades = []

    # Loop through rows to simulate backtest
    for i in range(1, len(df)):
        prev_m50 = df.loc[i-1, 'm50']
        prev_m200 = df.loc[i-1, 'm200']
        curr_m50 = df.loc[i, 'm50']
        curr_m200 = df.loc[i, 'm200']
        
        # Bullish crossover (Buy signal)
        if not in_trade and prev_m50 < prev_m200 and curr_m50 >= curr_m200:
            in_trade = True
            entry_price = df.loc[i, 'close']
            entry_date = df.loc[i, 'Date']
            df.loc[i, 'trade'] = 'Buy'
            
        # Bearish crossover (Close position)
        elif in_trade and prev_m50 > prev_m200 and curr_m50 <= curr_m200:
            in_trade = False
            exit_price = df.loc[i, 'close']
            exit_date = df.loc[i, 'Date']
            df.loc[i, 'trade'] = 'Close'
            
            trades.append({
                'Entry Date': entry_date,
                'Entry Price': entry_price,
                'Exit Date': exit_date,
                'Exit Price': exit_price,
                'PnL': exit_price - entry_price,
                'Return (%)': ((exit_price - entry_price) / entry_price) * 100
            })

    # Final summary dictionary
    summary = {
        'total_trades': len(trades),
        'winning_trades': sum(1 for t in trades if t['PnL'] > 0),
        'losing_trades': sum(1 for t in trades if t['PnL'] <= 0),
        'total_pnl': sum(t['PnL'] for t in trades),
        'average_return_%': sum(t['Return (%)'] for t in trades) / len(trades) if trades else 0,
        'trades': trades
    }

    # Output sample
    print(summary)
    return df,summary
# df.to_csv("backtest_result.csv", index=False)  # Optional export


def getOCAllExp():
    ac="icRax"
    isec = sb.getBreezeKey(ac)
    exp_dates = [
    "27-Mar-25", "03-Apr-25", "09-Apr-25", "17-Apr-25", "24-Apr-25",
    "29-May-25", "26-Jun-25", "31-Jul-25", "28-Aug-25", "25-Sep-25",
    "30-Oct-25", "27-Nov-25", "24-Dec-25"
]
    d_oc = sb2.getOptionChain(isec, 'NIFTY', exp_dates)
    #print(type(d_oc))
    #sutil.save_dict_to_file(d_oc, "getOptionChain.json")
    d_oc = sutil.load_dict_from_file("getOptionChain.json")
    #print(d_oc,type(d_oc))
    #exit(1)
    dt = now.strftime("%Y-%m-%d")
    tm= now.strftime("%H:%M:%S")
    param={'sym':'NIFTY', 'expdt':'27-Mar-25'}

    param_json = json.dumps(param)  # Convert dict to valid JSON
    data_json = json.dumps(d_oc)    # Convert fetched data to valid JSON

    # Format SQL query properly with escaped JSON strings
    sql = f"""
    INSERT INTO tblicdata (api, parameter, data, date, time) 
    VALUES ('getOptionChain', '{param_json}', '{data_json}', '{dt}', '{tm}')
    """
    #print(sql)

    if pc.exeSQL(sql) :
        print("Data stored in database")
    else:
        print("Error in storing data in database")

    #res,df=pc.getDF("select * from tblicdata where id=2")
    #doc = df.iloc[0]["data"]
    #print(doc)
if __name__=="__main__":
    getEQHist()
    #sb.genSaveBreezeKey('icRax',"51182333") #13-Apr-25