#pip install StockStats
#https://www.sqlitetutorial.net/sqlite-string-functions/
#https://pythondata.com/stockstats-python-module-various-stock-market-statistics-indicators/
#https://www.youtube.com/watch?v=2BrpKpWwT2A
#https://www.youtube.com/watch?v=0e-lsstqCdY
#https://www.youtube.com/watch?v=QAkOnV1-lIg

#import hs_pattern as hs
import raxLibSQL as rsl
import sys
import datetime as dt
print("Starting " + sys.argv[0] + str(dt.datetime.now()) )
import pandas as pd
import pandas_datareader.data as web
print("loaded pandas library " +  str(dt.datetime.now()) )
import conf_nse as nc
import sqlite3
from sqlite3 import Error
import time

import matplotlib.pyplot as plt
from matplotlib import style

import warnings
warnings.simplefilter(action='ignore', category=UserWarning) # do supress data frame warning



style.use('ggplot')

def getYahooData(s,sdt,edt):
    df = web.DataReader(s,'yahoo',sdt,edt)
    df['SMA20'] = df['Close'].rolling(20).mean()
    df['SMA50'] = df['Close'].rolling(50).mean()

    from stockstats import StockDataFrame as Sdf

    stock_df = Sdf.retype(df)
    df['rsi']=stock_df['rsi_14']


    del df['close_-1_s']
    del df['close_-1_d']
    del df['rs_14']
    del df['rsi_14']
    del df['closepm']	
    del df['closenm']	
    del df['closepm_14_smma']	
    del df['closenm_14_smma']


    return df
    
def getYahooDataRange():

    start =  dt.datetime(2018,1,1)
    end =  dt.datetime.today()
    cur=nc.conn.cursor()
    cur.execute("select symbol from nseMaster where bse30='Y'")
    slist=cur.fetchall()
    slist.append("^NSEI")
    slist.append("^NSEBANK")
    #print(slist)
    #slist=['RELIANCE.NS']
    #df = {}


    for s in slist:
        sym=str(s)
        s1=sym
        if (sym[0]!='^'):
            sym=s[0]
            s1=sym+".NS"
        print(s1)
        print("Getting Data from Yahoo for %s from %s to %s"  % (s1, str(start), str(end)))
        df=getYahooData(s1,start,end)
        print("Data saved to table" + s1 + str(dt.datetime.now()))
        if (sym=="^NSEI"):sym="NIFTY"
        if (sym=="^NSEBANK"):sym="BANKNIFTY"
        df.insert(loc=0,column='symbol',value=sym)
        #df.insert(loc=5,column='b havDate',value=sym)
        
        #df.insert(loc=2,column='bDate',value='')
        #df.assign(bDate=lambda x: x.index)
        #df.assign(bDate=lambda x: x.Date)
        #for col in df.columns:
        #    print(col)
        #print(df.index)
        #print(df)
        
        
        #df['bhavDate']=str(df.index)
        #print(df)
        
        #df['symbol']=s        
        #df.insert(loc=0,column='symbol',value=sym)
        #df['symbol']='Reliance'

        #nc.cur.execute('''DROP TABLE IF EXISTS cmDaily''')
        if (rsl.TableExists(nc.conn,'yahoo')==True):
            nc.cur.execute("delete from yahoo where symbol='"+sym+"'")
        df.to_sql('yahoo',nc.conn,if_exists='append')
        #sql="update yahoo set bhavDate=substr(Date,1,4)||substr(Date,6,2)||substr(Date,9,2) where symbol='"+sym+"'"
        #nc.cur.execute(sql)
        #print(sql)
        print("data Appended to yahoo " + sym)


getYahooDataRange()
#sql="update yahoo set bhavDate=substr(Date,1,4)||substr(Date,6,2)||substr(Date,9,2) where symbol='"+sym+"'"
sql="update yahoo set bhavDate=substr(Date,1,4)||substr(Date,6,2)||substr(Date,9,2)"
nc.cur.execute(sql)
#nc.conn.close()
print("Exiting " + sys.argv[0] + str(dt.datetime.now())) 

