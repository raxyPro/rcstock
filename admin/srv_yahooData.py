def getYahooData():

    from datetime import datetime
    import yfinance as yf
    import mplfinance as mpf
    start_date = datetime(2004, 5, 3)
    end_date = datetime(2024, 5, 3)
    data = yf.download('^NSEI', start=start_date, end=end_date,interval="1d")
    #data = yf.download('HCLTECH.NS', start=start_date, end=end_date,interval="1d")
    #mpf.plot(data,type='candle',mav=(3,6,9),volume=True,show_nontrading=True)
    #df = yf.download('RELIANCE.NS', start=start_date, end=end_date)
    data=data.rename(columns= lambda x: x.lower()).rename(columns={'adj close':'adjcl','volume':'vol'})
    data.reset_index()
    data.tail(5)

def getYahoo500Data():
    import yfinance as yf
    import pandas as pd
    import os 

    import pystock_conf as pc
    mydb = pc.getMSCon()
    con = mydb.cursor()



    def checkLastYahooDate():
        #---------------find out the last date of data available for NIFTY50 from yahoocls        
        sym='^NSEI'
        df=yf.download(sym, period="1y", interval="1d")
        print(df.tail(20))
        last_date_yahoo=df.index[-1].strftime('%d-%b-%y') 
        last_vol_yahoo=df['Volume'].iloc[-1]
        return last_date_yahoo,last_vol_yahoo
                
    def checkUpdate(last_date,sym):
        #---------------find out the last date of data available for sym in database
        
        if sym=='NIFTY':
            xsym='^NSEI'        
        else:
            xsym=sym+'.NS'
            
        f=rf'C:\Users\Hp\OneDrive\nseZips\yahoo\{sym}_{last_date}.csv'
        if os.path.exists(f):
            print(f"File already downloaded for {sym}")
            df = pd.read_csv(f) 
            #print(df.head(10))            
        else:
            print(f"File not downloaded for {sym}")
            df=yf.download(xsym, period="1y", interval="1d")
            df['Symbol']=sym
            df.to_csv(f)            

        sql=f"select max(dt) from tblbhav where ncode='{sym}' and intv='d'"
        con.execute(sql)
        last_date_db=con.fetchall()
        #print(last_date_db[0][0])
        if last_date_db[0][0]== None:
            print("no Record exists for ",sym)
            insertIntoDB(df,sym)
        else:
            #print("Record exists")
            last_date_db=last_date_db[0][0].strftime('%d-%b-%y')
            if last_date_db<last_date:
                print("Data needs to be updated for")
                insertIntoDB(df,sym)
            else:
                print("Data is upto date for ",sym)

    last_date_yahoo , last_vol_yahoo= checkLastYahooDate()
    print(last_date_yahoo,last_vol_yahoo)
    if last_vol_yahoo==0:
        #print("volume is zero, wait for volume to be available in yahoo data") 
        #exit(1)
        pass

    checkUpdate(last_date_yahoo,"NIFTY")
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
            checkUpdate(last_date_yahoo,symbol[0])
        except Exception as e:
            print(f"Error checkUpdate data for {symbol[0]}:", e)


def insertIntoDB(data,sym):
    import pandas as pd
    import pystock_conf as pc
    mydb = pc.getMSCon()
    con = mydb.cursor()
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
    # Prepare SQL insert statement (avoid potential SQL injection)
    insert_sql = """
    INSERT INTO tblbhav (ncode,intv,dt,opn, hgh, low, cls, acls,vol,mavol10,rsi14,ma20,ma50,ma100,ma200)
    VALUES (%s,'d',%s,%s, %s, %s, %s, %s, %s,%s,%s,%s,%s,%s,%s)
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

if __name__=="__main__":
    getYahooData()
    #getYahoo500Data()