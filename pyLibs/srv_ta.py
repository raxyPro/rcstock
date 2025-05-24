import yfinance as yf
import sqlite3
from datetime import datetime, timedelta

def getNSaveYahooData(prd,s, eDate, intv):
    print("enter getNSaveYahooData")

    if prd == "":
       prd="EQ"
    print(datetime.now())
    conn = sqlite3.connect('c:\\raxdata\\raxStock.db')
    # print ("Opened database successfully")
    cur = conn.cursor()
    sql = f"delete from tblCashBhav where nseCode='{s}' and intv='{intv}'"
    cur.execute(sql)
    print("Existing Data Deleted")

    ret_str = ""

    if intv in ["1d","1wk"]:
        start_date = datetime(2010, 1, 1)
    if intv == "1mo":
        start_date = datetime(2000, 1, 1)
    if intv=="1h":
        start_date = eDate - timedelta(days=60)
    if intv=="15m":
        start_date = eDate - timedelta(days=30)

    end_date = eDate
    sql = f"select tdt from tblCashBhav where nseCode='{s}' and intv='{intv}' order by dtser desc limit 1"
    # print(sql)
    cur.execute(sql)
    res = cur.fetchall()
    # print(res)
    cnt = len(res)
    if intv in ["1h", "15m"]:
        cnt=0
    fetchData = True
    if cnt == 0:
        ldt = start_date

    if cnt > 0:
        # print(res[0])
        ldt = res[0][0]
        if intv=="1mo": #from month take the last month date and do not add 1 otherwise yahoo will note fetch data
            ldt = datetime.strptime(ldt, "%d-%b-%Y")
        else:
            ldt = datetime.strptime(ldt, "%d-%b-%Y") + timedelta(days=1)
        # print("last date is", ldt)
        if ldt == eDate:
            ret_str = f"{s} {intv} upto date"
            fetchData = False

    if fetchData == True:
        if s[0:1] =="^":
            s1 = s
        else:
            s1 = s + ".NS"
        print(f"start yahoo download for {s1} ,{ldt},{eDate},{intv}",datetime.now())
        data = yf.download(s1, start=ldt, end=eDate, interval=intv)
        data = data.rename(columns=lambda x: x.lower()).rename(columns={'adj close': 'adjcl', 'volume': 'vol'})
        print("end yahoo download", datetime.now())
        # print(s,ldt,eDate,len(data)," rows downloaded")
        ret_str = ret_str + f"{s1} {intv} {len(data)} downloaded "
        dupl_count, insert_count, error_count = 0, 0, 0
        print("start db update", datetime.now())
        for i, row in data.iterrows():
            # print(type(i))
            dt = i.strftime("%d-%b-%Y")
            tm = i.strftime("%H-%M-%S")
            dtser = i.strftime("%Y%m%d%H%M%S")
            o1 = row.open
            h1 = row.high
            l1 = row.low
            c1 = row.close
            v1 = row.vol
            #            rsi=row.rsi
            #            s20 =row.sma20
            #            s50=row.sma50
            #            s100=row.sma100
            #            s200=row.sma200
            # print(s)
            sql = f"""
            insert into tblCashBhav(Prd,nseCode,tdt,ttm,intv,opn,high,low,cls,vol,dtser) values
            ('{prd}','{s}','{dt}','{tm}','{intv}',{o1},{h1},{l1},{c1},{v1},{dtser})
            """
            # print(sql)
            try:
                cur.execute(sql)
                #conn.commit()
                # print(dt,o1,h1,c1,l1,"Inserted")
                insert_count = insert_count + 1
            except Exception as e:
                if "UNIQUE constraint failed" in str(e):
                    dupl_count = dupl_count + 1
                    # print(print(dt,o1,h1,c1,l1,"Exists"))
                    pass
                else:
                    print("An error occurred:", str(e))
                    error_count = error_count + 1
        conn.commit()
        print("end db update", datetime.now())
        ret_str = ret_str + f"insert count {insert_count} exists count {dupl_count} error count {error_count}"
        cur.close()
        conn.close()
    return ret_str


def rsi(close, periods=14):

    close_delta = close.diff()

    # Make two series: one for lower closes and one for higher closes
    up = close_delta.clip(lower=0)
    down = -1 * close_delta.clip(upper=0)

    ma_up = up.ewm(com=periods - 1, adjust=True, min_periods=periods).mean()
    ma_down = down.ewm(com=periods - 1, adjust=True, min_periods=periods).mean()

    rsi = ma_up / ma_down
    rsi = 100 - (100 / (1 + rsi))
    return rsi

def doIndCalc(data):
    data['rsi'] = rsi(data['close'])
    data['sma20'] = data['close'].rolling(window=20).mean()
    data['sma50'] = data['close'].rolling(window=50).mean()
    data['sma100'] = data['close'].rolling(window=100).mean()
    data['sma200'] = data['close'].rolling(window=200).mean()
    return data

def getDFSql(sql):
    import sqlite3
    import pandas as pd
    #print ("Opened database successfully")
    conn = sqlite3.connect('c:\\raxdata\\raxStock.db')
    df=pd.read_sql(sql,conn)
    df.rename(columns={'cls': 'close','opn':'open'}, inplace=True)
    conn.close()
    return df

def getFOList():
    import pandas as pd
    import os

    
    #fl=os.getenv('APPDEV') + "\\Projects\\pyStock\Data\\RSI80-Analysis.xlsx"
    #df = pd.read_excel(fl, sheet_name='FOStocks', skiprows=1)

    #returning few symbols
    s_d={'symbol':['RELIANCE','HCLTECH']}
    df = pd.DataFrame(s_d)
    

    l=df['symbol'].to_list()
    return df,l
    # df.drop(1,inplace=True)

def doHourAnalysis_copy():
    import importlib
    import srv_ta as sta

    importlib.reload(sta)
    lst = sta.getFOList()

    ra = []
    rz = []
    rv = []
    rv_p = []
    d = {}
    for s in lst:
        df = sta.getDFSql(f"select * from tblCashBhav where nseCode='{s}' and intv='1h' order by id ")
        df = sta.doIndCalc(df)
        l = len(df) - 1
        rsi = df.iloc[l].rsi
        p_rsi = df.iloc[l - 1].rsi
        if rsi >= 80:
            a = "RSI in Great bullish Zone"
        elif rsi >= 70:
            a = "RSI in Super bullish Zone"
        elif rsi >= 60:
            a = "RSI in Good bullish Zone"
        else:
            a = "RSI in Bearish Zone"
        rz.append(a)
        rv.append(rsi)
        rv_p.append(p_rsi)
        if p_rsi < 50 and rsi > 50:
            ra.append("RSI 50 Cross")
        else:
            ra.append("")

    d['Stock'] = lst
    d['rsi'] = rv
    d['rsi_p'] = rv_p
    d['rsi_z'] = rz
    d['rsi_a'] = ra
    # print(d)
    dfa = pd.DataFrame(d)
    # dfa.sort_values(by='rsi_a',ascending=False).head(10)
    df_rsi = pd.read_csv(r"C:\Users\Hp\Downloads\rsi-dmw.csv")
    # df_rsi
    df_arsi = dfa.merge(df_rsi)
    df_arsi.sort_values(by='rsi_a', ascending=False).head(10)
    df_arsi_filt = df_arsi.query("rsi_a!='' or rsi>=80").copy()
    df_arsi_filt.to_csv(r"C:\Users\Hp\Dropbox\AppDev\Projects\pyStock\Data\Hourly-Analysis.csv")
    # sta.SaveDF2DB("Hourly-Analysis",df_arsi)


if __name__=="__main__":

    

    df_fo,l=getFOList()
    

    #print(l)
    #exit(1)
    #df_fo=sta.getDFSql("select nseCode from tblStockGroup where nseGroup='nse500'")

    break_loop=False
    for i,row in df_fo.iterrows():
        if break_loop==True:
            print("loop broken")
            exit 
        
        s=row.symbol
        ic=""
        print(s,ic)
        print(datetime.now())
        tDate=datetime(2024,5,8)
        r=getNSaveYahooData("EQ",s,tDate,"1mo")
        print(r)
        r=getNSaveYahooData("EQ",s,tDate,"1d")
        print(r)
        r=getNSaveYahooData("EQ",s,tDate,"1wk")
        print(r)
        r=getNSaveYahooData("EQ",s,tDate,"1h")
        print(r)
        #if s=="TCS":
        #    
        #print(r)
        #print(datetime.now())
        #print(r)
        #r=getNSaveYahooData(cur,"INFY.NS",tDate,"1mo")
        #print(r)
        #r=getNSaveYahooData(cur,"INFY.NS",tDate,"1wk")
        #print(r)