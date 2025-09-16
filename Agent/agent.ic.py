import os,sys,time,datetime

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"

import pandas as pd
from dhanhq import dhanhq

key="52957648" #12-Sep-25

access_token="eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzUxMiJ9.eyJpc3MiOiJkaGFuIiwicGFydG5lcklkIjoiIiwiZXhwIjoxNzU4MTgxOTI1LCJ0b2tlbkNvbnN1bWVyVHlwZSI6IlNFTEYiLCJ3ZWJob29rVXJsIjoiIiwiZGhhbkNsaWVudElkIjoiMTEwNTYzNjE3NCJ9.zIMjJzw9xCCKfwONkpqn7-lJxdfmoQ16rcXHfcz4UnoLMtHAI9lLCOlnqKcmuGUDYRtAYRwKBcbrduU4mnLkkw"
client_id = "1105636174"
dhan = dhanhq(client_id,access_token)


def getDailyData(sym,from_date,to_date):
    if 'NIFTY' in   sym:
        exg="IDX_I"
        inst = "INDEX"
    else:
        exg="NSE_EQ"
        inst = "EQUITY"
    sec_id=getSecID(sym)
    print(f"getting data for {sym} id {sec_id} from {from_date} to {to_date} exg {exg} inst {inst}")
    dd=dhan.historical_daily_data(
        security_id=str(sec_id),
        exchange_segment=exg,
        instrument_type=inst,
        expiry_code=0,
        from_date=from_date.strftime('%Y-%m-%d'),
        to_date=to_date.strftime('%Y-%m-%d')
    )
    #print(dd)
    #exit(1)
    df=pd.DataFrame(dd['data'])
    df['date'] = [datetime.datetime.utcfromtimestamp(ts) for ts in df['timestamp']]
    df["date_ist"] = [datetime.datetime.utcfromtimestamp(ts) + datetime.timedelta(hours=5, minutes=30) for ts in df["timestamp"]]


    return df


def getSecID(sym):

    def getEquityID( sym):
        fl=master_data+"api-scrip-master_compact.csv"
        df = pd.read_csv(fl, low_memory=False)
        fl = (df['SEM_INSTRUMENT_NAME'] == 'EQUITY') & (df['SEM_TRADING_SYMBOL'] == sym) & (df['SEM_EXM_EXCH_ID'] == 'NSE')
        secID = df[fl]['SEM_SMST_SECURITY_ID'].iloc[0]
        return secID

    def getIndexID( sym):
        fl=master_data+"api-scrip-master_compact.csv"
        df = pd.read_csv(fl, low_memory=False)
        fl = (df['SEM_INSTRUMENT_NAME'] == 'INDEX') & (df['SEM_TRADING_SYMBOL'] == sym) & (df['SEM_EXM_EXCH_ID'] == 'NSE')
        secID = df[fl]['SEM_SMST_SECURITY_ID'].iloc[0]
        return secID
    
    if 'NIFTY' in sym:
        return getIndexID(sym)
    return getEquityID(sym)

#secid=getSecID('TCS')

#load configurations
import agent_config as ac
master_data = ac.get_config()['datafiles'] + "\\master\\"
dhan_data= ac.get_config()['datafiles'] + "\\dhan\\"
tdt,pdt = ac.getTradeDates()
#print(tdt,pdt)

import time
trade_date=tdt
#print(time.localtime().tm_hour)
if time.localtime().tm_hour<18:
    trade_date=pdt
    print("trade is not closed yet")

print("Trade Date is " , trade_date)

#load symbol files if not already downloaded today. download once a day
symfileSaved=dhan_data+"symbols_detail.csv"
download_file=False 
if os.path.exists(symfileSaved):
    mtime = os.path.getmtime(symfileSaved)
    mdate = datetime.datetime.fromtimestamp(mtime).date()
    print(mdate,trade_date)
    
    if mdate == trade_date.date():
        print("symbol file already downloaded today")
    else:
        print("symbol file is old, downloading new one")
        os.remove(symfileSaved)
        download_file=True
else:
    print("symbol file not present, downloading new one")
    download_file=True
if download_file:
    symFileLive=r"https://images.dhan.co/api-data/api-scrip-master-detailed.csv"
    df=pd.read_csv(symFileLive, low_memory=False)
    df.to_csv(symfileSaved,index=False)
else:
    df=pd.read_csv(symfileSaved, low_memory=False)
#print(df.head())
cols=['INSTRUMENT','UNDERLYING_SYMBOL','SYMBOL_NAME','SECURITY_ID']
symdf = df[((df['INSTRUMENT'] == 'EQUITY') & (df['SERIES'] == 'EQ')) | (df['INSTRUMENT'] == 'INDEX')][cols]
print(symdf)

   #do a check whether to proceed with data download
   # logic is that see todays date and see if the last date in dhan download is matches with the date for this purpose use nifty

from_date = trade_date - datetime.timedelta(days=500)
to_date = trade_date


df=getDailyData('NIFTY',from_date,trade_date)
if df.empty:
    print("no data downloaded for trade date",trade_date)
    exit(0)
else:
    last_date = None
    if not df.empty:
        print(df.tail())
        last_date = df['date_ist'].max().date()
    print("last date in data is ",last_date)

DOWNLOAD_SYMBOLS=False
if DOWNLOAD_SYMBOLS:
    #loading nse500 symbols
    df=pd.read_csv(master_data+"ind_nifty500list.csv")
    syms=df['Symbol'].tolist()
    #print(syms)
    syms.append('NIFTY')
    #syms=['NIFTY','TCS','RELIANCE','HDFCBANK','INFY','ICICIBANK','KOTAKBANK']
    to_date=last_date
    print(from_date,last_date )
    for sym in syms:
        try:
            out_file = dhan_data + f"{sym}_{to_date.strftime('%Y-%m-%d')}_dhan.csv"
            if os.path.exists(out_file):
                print(f"{out_file} already exists, skipping.")
                continue
            dd=getDailyData(sym,from_date,to_date)
            #print(dd)
            df.to_csv(out_file,index=False)
        except Exception as e:
            print("error:",e)

DOWNLOAD_TODAY_MARKET_DATA=True
if DOWNLOAD_TODAY_MARKET_DATA:
    dhan.marketfeed()