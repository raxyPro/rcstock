import datetime
from importlib.resources import path
import os
from sys import path

import pandas as pd,numpy as np
from datetime import datetime

from ic import ic_key
from ic.futopt import getOptionChainLive
from ic.ic_util import saveJson, jsonExists, file_latest

pos_col_map={'datetime': 'dt',
             'stock_code': 'ic_sym',
             'segment': 'seg',
             'product_type': 'prd',
             'exchange_code': 'exg',
             'open_interest': 'oi',
             'expiry_date': 'expdt',
             'strike_price': 'stk',
             'right': 'right',
             'action': 'act',
             'quantity': 'qty',
             'average_price': 'avg',
             'settlement_id': 'stlcode',
             'margin_amount': 'margin',
             'ltp': 'ltp',
             'price': 'prc',
             'stock_index_indicator': 'si_ind',
             'cover_quantity': 'cov_qty',
             'stoploss_trigger': 'sl_trig',
             'stoploss': 'sl',
             'take_profit': 'tp',
             'available_margin': 'av_margin',
             'squareoff_mode': 'sqf_mode',
             'mtf_sell_quantity': 'mtf_sqty',
             'mtf_net_amount_payable': 'mtf_nap',
             'mtf_expiry_date': 'mtf_edt'
            }

def map_pos_col(col):
    rcol=[]
    for c in col:
        if c in pos_col_map:
            new = pos_col_map[c]
            rcol.append(new)
        else:
           rcol.append(c)
    return rcol

def getHistQuotes(sym,intv,from_date,to_date):


    print(sym, intv, from_date, to_date)
    #exit(0)
    isec = ic_key.getBreezeKey("icRax")
    data = isec.get_historical_data(interval=intv,
                                    from_date=from_date,
                                    to_date=to_date,
                                    stock_code=sym,
                                    exchange_code="NSE",
                                    product_type="cash",
                                    right='',
                                    strike_price=0,
                                    expiry_date='')
    
    return data    


def getHistQuotes_Cache(sym, intv, from_date, to_date):
    cont = f"{sym}_{intv}_{from_date}_{to_date}"

    pp = jsonExists(cont)
    if pp is None:  
        pp = getHistQuotes(sym, intv, from_date, to_date)
        saveJson(cont, pp)
    return pp

def getHistDataDF(dd):

    df=pd.DataFrame(dd["Success"])
    df.columns=map_pos_col(df.columns)
    cols_for_num = ['open', 'high', 'low', 'close', 'prev_close', 'volume']
    for c in cols_for_num:  
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors='coerce')
    df['dt'] = pd.to_datetime(df['dt'])
    df['expdt'] = pd.to_datetime(df['expdt'], errors='coerce')
    return df

def getCashLive(sym, intv, from_date,to_date,from_cache):
    from_datetime = datetime.strptime(from_date, "%d-%m-%Y").strftime("%Y-%m-%d")
    to_datetime = datetime.strptime(to_date, "%d-%m-%Y").strftime("%Y-%m-%d")
    print(f"Fetching historical data for {sym} from {from_datetime} to {to_datetime} with interval '{intv}' (from_cache={from_cache})...")
    if from_cache :
        dd= getHistQuotes_Cache( sym, intv, from_datetime,to_datetime)
    else:
        dd = getHistQuotes( sym, intv, from_datetime, to_datetime)
    df = getHistDataDF(dd)
    return df


if __name__ == "__main__":
    sym="NIFTY" #CNXBAN NIFTY
    print("loading Cash Data ",datetime.now())
    #"Interval should be either '1minute', '5minute', '30minute', or '1day'"
    df=getCashLive(sym,"1day","23-05-2025","23-05-2026",from_cache=True)
    print(df.columns)
    print(df.dtypes)
    print(df.head(5))
    print("loading Cash Data Completed ",datetime.now())
"""
def getTrend(isec, sym):
    import pandas as pd
    
    data=getHistData(isec,sym)

    df = pd.DataFrame(data["Success"])
    rcnt = df.shape[0]
    if rcnt == 0:
        long_term, med_term, short_term, super_trend = "No Data Stage 1"
        exit(0)
    df = df[['stock_code', 'datetime', 'open', 'high', 'low', 'close','volume']]
    # computing sma for 14day & 30day period
    df['sma20'] = df.close.rolling(20).mean()
    df['sma50'] = df.close.rolling(50).mean()
    df['sma100'] = df.close.rolling(100).mean()
    df['sma200'] = df.close.rolling(200).mean()
    df['sma10v'] = df.volume.rolling(10).mean()
    #print(df)
    # convert the 'datetime' column to Date format & other columns to number format
    df['datetime'] = pd.to_datetime(df['datetime'])
    for column in df.columns:
        if column == 'datetime':
            pass
        elif column == 'stock_code':
            pass
        else:
            df[column] = df[column].astype(float)
    df = df.dropna()

    # analyze the trend
    rcnt = df.shape[0]
    if rcnt > 0:
        # len(df)
        # display(df.iloc[rcnt-1])
        r = df.iloc[rcnt - 1]
        # print(f"Analysis for {r.stock_code}")
        long_term = 'Long Term is' + (' Bullish ' if r.close > r.sma200 else ' Bearish')
        med_term = 'Medium Term is' + (' Bullish ' if r.close > r.sma50 else ' Bearish')
        short_term = 'Short Term is' + (' Bullish ' if r.close > r.sma20 else ' Bearish')
        super_trend = 'Super Trend is' + (
            ' Bullish ' if r.close > r.sma20 and r.sma20 > r.sma50 and r.sma50 > r.sma200 else ' Range')
    else:
        long_term, med_term, short_term, super_trend = "No Data Stage 2"
    
    print(long_term)
    print(med_term)
    print(short_term)
    print(super_trend)
    

    return df, long_term, med_term, short_term, super_trend

"""