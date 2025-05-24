def getYahooData():

    from datetime import datetime
    import yfinance as yf
    import mplfinance as mpf
    start_date = datetime(2004, 5, 3)
    end_date = datetime(2024, 5, 3)
    data = yf.download('HCLTECH.NS', start=start_date, end=end_date,interval="1d")
    #mpf.plot(data,type='candle',mav=(3,6,9),volume=True,show_nontrading=True)
    #df = yf.download('RELIANCE.NS', start=start_date, end=end_date)
    data=data.rename(columns= lambda x: x.lower()).rename(columns={'adj close':'adjcl','volume':'vol'})
    data.reset_index()
    data.tail(5)

def insertIntoDB(data,sym,last_date,flag):
    print(sym,last_date,flag)
    import pandas as pd
    import pystock_conf as pc
    mydb = pc.getMSCon()
    con = mydb.cursor()
    if flag=='del':
        con.execute(f"delete from tblbhav where ncode='{sym}' and intv='d'" )
        mydb.commit()
    from datetime import datetime
    import pandas_ta as ta
    print(datetime.now())
    
    # fetching data
    df = data.reset_index()
    #print(df.head(5))
    
    df['Date'] = pd.to_datetime(df['Date'])
    df['Date'] = df['Date'].dt.strftime('%Y-%m-%d')
    df['rsi14'] = ta.rsi(df['Close'], length=14)
    df['mavol10'] = df['Volume'].rolling(window=10).mean()
    df['ma20'] = df['Close'].rolling(window=20).mean()
    df['ma50'] = df['Close'].rolling(window=50).mean()
    df['ma100'] = df['Close'].rolling(window=100).mean()
    df['ma200'] = df['Close'].rolling(window=200).mean()
    df = df[df['Date'] > last_date]
    print(last_date)
    print(df.tail(10))
    #exit(1)
    # Prepare SQL insert statement (avoid potential SQL injection)
    insert_sql = """
    INSERT INTO tblbhav (ncode,intv,dt,tm,opn, hgh, low, cls, acls,vol,mavol10,rsi14,ma20,ma50,ma100,ma200)
    VALUES (%s,'d',%s,'00:00:00',%s, %s, %s, %s, %s, %s,%s,%s,%s,%s,%s,%s)
    """
    
    data = [
        (
            row['Symbol'],
            row['Date'],
            row['Open'],
            row['High'],
            row['Low'],
            row['Close'],
            row['Adj Close'],
            row['Volume'],
            row['mavol10'],
            row['rsi14'],
            row['ma20'],
            row['ma50'],
            row['ma100'],
            row['ma200']
        ) 
        for index, row in df.iterrows()
    ]

    try:
        # Batch insert all data points
        con.executemany(insert_sql, data)
        mydb.commit()  # Commit the entire batch at once
        print(f"Downloaded and inserted data ",sym,con.rowcount)

    except Exception as e:
        print(f"Error downloading data ", e)

    # Close the database connection
    print(datetime.now())
    mydb.close()

def getYahoo500Data(intv):
    import yfinance as yf
    import pandas as pd
    import os 

    import pystock_conf as pc
    import os
    mydb = pc.getMSCon()
    con = mydb.cursor()
    yintv={'d':'1d','w':'1wk','m':'1mo'}
    yperiod={'d':'1y','w':'5y','m':'max'}
    last_date_yahoo=''
    last_vol_yahoo=0

    def checkLastYahooDate():
        #---------------find out the last date of data available for NIFTY50 from yahoocls        
        sym='^NSEI'
        
        df=yf.download(sym, period=yperiod[intv], interval=yintv[intv])
        print(df.tail(2))
        last_date=df.index[-1].strftime('%Y-%m-%d') 
        #last_date_yahoo=df.index[-1].strftime('%d-%b-%y') 
        last_vol=df['Volume'].iloc[-1]
        return last_date,last_vol
                
    def checkUpdate(sym):
        #---------------find out the last date of data available for sym in database
        
        if sym=='NIFTY':
            xsym='^NSEI'        
        else:
            xsym=sym+'.NS'
            
        f=rf'C:\Users\Hp\OneDrive\nseZips\yahoo\{sym}_{last_date_yahoo}-{intv}.csv'
        download_file=True
        if os.path.exists(f):
            print(f"File already downloaded for {sym}")
            df = pd.read_csv(f) 
            vol = df['Volume'].iloc[-1]
            download_file=False
            #print(df.head(10))            
        if download_file:
            print(f"Downloading File for {sym}")
            df=yf.download(xsym, period=yperiod[intv], interval=yintv[intv])
            df['Symbol']=sym
            df.to_csv(f)            

        sql=f"select dt,vol,ncode,intv,tm,opn,cls from tblbhav where ncode='{sym}' and intv='{intv}' order by dt desc limit 3"
        #print(sql)
        res,df1=pc.getDF(sql)
        df1.reset_index(drop=True,inplace=True)
        if not df1.shape == (0,0) :
            dt = df1['dt'].iloc[0]
            vol = df1['vol'].iloc[0]
        else:
            dt = None
            vol = None
        
        if dt == None:
            print("no Record exists for ",sym)
            insertIntoDB(df,sym)
        else:
            #print("Record exists")
            last_date_db=dt.strftime('%Y-%m-%d')
            if last_date_db<last_date_yahoo:
                print("Data needs to be updated for")
                #df=df.query(f"Date>'{last_date_db}'")
                insertIntoDB(df,sym,last_date_db,'')
            else:
                print("Data is upto date for ",sym)

                #pc.exeSQL(f"update tblbhav set vol={vol} where ncode='{sym}' and intv='d' and dt='{dt}'")
        
        #-------
    last_date_yahoo , last_vol_yahoo= checkLastYahooDate()
    print(last_date_yahoo,last_vol_yahoo)
    #exit(1)
    #if last_vol_yahoo==0:
    #    print("volume is zero, wait for volume to be available in yahoo data") 
    #    exit(1)

    checkUpdate("NIFTY")
    #exit(1)

    sql="select ncode from tblstockmaster where ncode in (select ncode from tblgroup where grp='Nifty500')"
    con.execute(sql)
    symdf=con.fetchall()
    symbols=symdf
    #symbols=symdf['ncode'].tolist()
    #print(symbols)
    for symbol in symbols:
        try:
            print(symbol[0])
            checkUpdate(symbol[0])
        except Exception as e:
            print(f"Error checkUpdate data for {symbol[0]}:", e)
    
if __name__=="__main__":

    getYahoo500Data('d')


    #import pystock_conf as pc
    #pc.exeSQL("update tblbhav set tm='00:00:00' where tm is null;")

