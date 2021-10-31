#data download and service

# 22-Aug-21 - Yahoo Library Not Working
# pip install StockStats
# https://www.sqlitetutorial.net/sqlite-string-functions/
# https://pythondata.com/stockstats-python-module-various-stock-market-statistics-indicators/
# https://www.youtube.com/watch?v=2BrpKpWwT2A
# https://www.youtube.com/watch?v=0e-lsstqCdY
# https://www.youtube.com/watch?v=QAkOnV1-lIg
# import hs_pattern as hs
import datetime as datetime
import pandas as pd
import pandas_datareader.data as web
import pystock_conf as pConf
import time
import matplotlib.pyplot as plt
import yfinance as yf
from pandas._libs.tslibs.parsing import tzoffset

import utilservice as utsrv
import kiteservice as ks

def getYahooData(s, sdt, edt):
    # df = web.DataReader(s,'yahoo',sdt,edt)
    sdt = sdt.strftime("%Y-%m-%d")
    edt = edt.strftime("%Y-%m-%d")
    print(sdt, edt)
    # exit(1)
    df = yf.download(s, sdt, edt, progress=False)
    df['SMA20'] = df['Close'].rolling(20).mean()
    df['SMA50'] = df['Close'].rolling(50).mean()

    from stockstats import StockDataFrame as Sdf

    stock_df = Sdf.retype(df)
    df['rsi'] = stock_df['rsi_14']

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
    con = pConf.getMSCon()
    pConf.exeSQLCon("truncate tblyahoo", con)
    sqcon = pConf.GetSQALCCon('Local')
    start = datetime.datetime(2021, 1, 1)
    end = datetime.datetime.today()


    res, data1 = pConf.getDataCon("select nsecode from tblstockmaster where fostock='Y' limit 2", con)
    # print(data1)
    slist = []
    slist.append("^NSEI")
    slist.append("^NSEBANK")

    for d in data1:
        s = d['nsecode']
        slist.append(s + ".NS")
    # print(slist)

    # print(slist)
    # slist=['RELIANCE.NS']
    # df = {}

    for s in slist:
        print("Getting Data from Yahoo for %s from %s to %s" % (s, start, end))
        df = getYahooData(s, start, end)
        print("Data saved to table" + s + str(datetime.datetime.now()))
        sym = s.replace(".NS", "")
        if (s == "^NSEI"): sym = "NIFTY"
        if (s == "^NSEBANK"): sym = "BANKNIFTY"
        df.insert(loc=0, column='symbol', value=sym)  # insert a column for symbol
        # df['sno'] = range(1, len(df) + 1)
        # to change the data base index name, first reset index and change then change the column name and then set the column to index
        df.reset_index(inplace=True)
        df.rename(columns={'symbol': 'sym', 'open': 'opn', 'close': 'cls', 'volume': 'vol', 'Date': 'dt'}, inplace=True)
        df.rename(columns={'index': 'dt'}, inplace=True)
        df.set_index('dt', inplace=True)
        del df['adj close']
        # df.to_excel('data.xlsx')
        # print(df.columns)
        # print(df.index)
        # print(df)
        # exit(1)
        df.to_sql('tblyahoo', sqcon, if_exists='append')
        # sql="update yahoo set bhavDate=substr(Date,1,4)||substr(Date,6,2)||substr(Date,9,2) where symbol='"+sym+"'"
        # nc.cur.execute(sql)
        # print(sql)
        #print("data Appended to yahoo " + sym)
def updateTodayQuotes(tdt):
    con = pConf.getMSCon()
    symlist = utsrv.getfosymbols()
    #symlist=['NSE:RELIANCE']
    quotes = ks.getKiteQuote(symlist)  # last quote of stock
    #print(quotes)
    ret_q = {}
    for q in quotes:
        ns=q.replace("NSE:","")
        #print(ns)
        #print(quotes[q])
        dt = quotes[q]['last_trade_time']
        ltp=quotes[q]['last_price']
        o1=quotes[q]['ohlc']['open']
        h1=quotes[q]['ohlc']['high']
        l1=quotes[q]['ohlc']['low']
        c1=quotes[q]['ohlc']['close']
        gl = ((ltp - o1) / o1) * 100
        #print(dt,ltp,o1,h1,l1,c1)
        sql = f"select count(*) as count from tblyahoo where sym='{ns}' and dt='{tdt}'"
        print(sql)
        res, data1 = pConf.getDataCon(sql,con)
        cnt = int(data1[0]['count'])
        if cnt==0:
            sql = f"insert into tblyahoo(sym,dt) values('{ns}','{tdt}') "
            pConf.exeSQLCon(sql,con)
            sql = f"update tblyahoo set sym='{ns}',dt='{dt}',opn={o1},high={h1},low={l1}, "
            sql = sql + f" cls={c1}  where sym='{ns}' and dt='{tdt}'"
            pConf.exeSQLCon(sql,con)
            #print("data inserted for " + ns + tdt)
        else:
            #print("data exists for " + ns + tdt)
            pass


    #print(quotes)
def getYahooDataWeb():
    dt = datetime.datetime(2021, 10, 20)
    dt1 = datetime.datetime(2021, 10, 22).strftime("%Y-%m-%d")
    #print(dt1)
    sql = f"select sym,dt,count(*) from tblyahoo where dt='{dt1}' group by sym,dt "
    #print(sql)
    res,ds = pConf.getData(sql)
    #print(ds)
    #exit(1)
    l=len(ds)
    if l==0:
        getYahooDataRange()
        updateTodayQuotes(dt1)
        return f"Data Download for {dt1}"
    else:
        return f"Data Already Download for {dt1}"




def getTradeAlert():
    cols=['sym','cnt','dt','tm','cls','rsi','trade_alert']

    sql = "select * from tblyahoo where typ='Opt15min' and dt='2021-10-28' and trade_alert = 'RSI Cross 60 - Buy Alert'"
    sql = sql + " order by dt desc, tm desc"


    #return sql
    res,data=pConf.getData(sql)
    tbl = "<table border=1><thead>"
    for c in cols:
        tbl = tbl + f"<th>{c}</th>"
    tbl = tbl + "</thead>"
    tbl = tbl + "<tbody>"
    for d in data:
        tbl = tbl + "<tr>"
        for c in cols:
            tbl = tbl + f"<td>{d[c]}</td>"
        tbl = tbl + "</tr>"
    tbl = tbl + "</tbody>"
    tbl = tbl + "</table>"
    return tbl

def ProcessHistDataDf(dl,sym,d_sym,intv):
    l = []
    t = 0
    for d in dl:
        dct = {}
        t = t+1
        d1 = d['date']
        tm = d1.strftime("%H:%M")
        o1 = d['open']
        h1 = d['high']
        l1 = d['low']
        c1 = d['close']
        v1 = d['volume']
        dct['sno'] = t
        dct['sym'] = sym
        dct['cnt'] = d_sym
        dct['date'] = d1
        dct['tm'] = tm
        #dct['inst'] = inst
        dct['open'] = o1
        dct['high'] = h1
        dct['low'] = l1
        dct['close'] = c1
        dct['volume'] = v1
        # dct['cdl_1d']=''
        # dct['cdl_2d']=''
        # dct['cdl_3d']=''
        dct['sma20'] = 0
        dct['sma50'] = 0
        dct['s2050'] = ''
        dct['rsi'] = 0
        #dct['alert_bs'] = ''
        dct['trade_alert'] = ''
        l.append(dct)
    df = pd.DataFrame(l)

    df['sma20'] = df['close'].rolling(20).mean()
    df['sma50'] = df['close'].rolling(50).mean()

    # df['ema20'] = df['close'].ewm(span = 20, adjust = False).mean()
    # df['ema50'] = df['close'].ewm(span = 50, adjust = False).mean()
    # print(df)
    #print(datetime.datetime.today().strftime("%H-%M-%S %f" ))
    from stockstats import StockDataFrame as Sdf

    stock_df = Sdf.retype(df)
    df['rsi'] = stock_df['rsi_14']

    del df['close_-1_s']
    del df['close_-1_d']
    del df['rs_14']
    del df['rsi_14']
    del df['closepm']
    del df['closenm']
    del df['closepm_14_smma']
    del df['closenm_14_smma']
    #df.reset_index(inplace=True)     #clear index
    #df.set_index('sno',inplace=True) #set new index
    #print(df.columns)
    #print(df.index)
    #print(df)
    #exit(1)
    #print(datetime.datetime.today().strftime("%H-%M-%S %f"))
    #print(df.index)
    #exit(1)
    t_alert=[]
    for i in reversed(range(len(df))):
        alert_str=""
        # df.at[df.index[i],'cdl_1d']='Shadow' + str(i)
        rw = df.loc[df.index[i]]
        p_rw = df.loc[df.index[i-1]]
        dt = df.index[i].strftime("%d-%m %H:%M")

        sym = rw.sym
        # tm = rw.tm
        o1 = rw.open
        h1 = rw.high
        l1 = rw.low
        c1 = rw.close
        rsi = rw.rsi.round(2)
        p_rsi = p_rw.rsi.round(2)

        # em20 = rw.ema20.round(2)
        # em50 = rw.ema50.round(2)
        s20 = rw.sma20.round(2)
        s50 = rw.sma50.round(2)

        if s20 > s50:
            df.at[df.index[i], 's2050'] = 'Bullish'
        if s20 < s50:
            df.at[df.index[i], 's2050'] = 'Bearish'
        """            
        if l1 < s50 and c1 > s20:
                alert_str = alert_str + 'Bullish Candle Pierece sma20 and sma50 - Buy'
        if h1 < s20 and c1 < s50:
                alert_str = alert_str + 'Bearish Candle Pierece sma20 and sma50 - Sell'
        """
        if p_rsi < 40 and rsi > 40:
            aname='RSI Cross 40 - Buy Alert'
            alert_str = alert_str + aname
        if p_rsi < 60 and rsi > 60:
            aname='RSI Cross 60 - Buy Alert'
            alert_str = alert_str + aname

        df.at[df.index[i], 'trade_alert'] = alert_str
        #a_bs = rw.alert_bs
        a_ds = rw.trade_alert
        # print(dt,sym,o1,h1,l1,c1,rsi,s20,s50,rw.e2050,a_bs,a_ds)
    #df.tail(50)
    return df

def KiteDataExists(con,typ,sym,d_sym,tdt,tm):
    'the function to be implemented later'
    sql = ""
    if typ=='CashDay':
        sql = f"select sym,dt from tblyahoo where sym='{sym}' and dt='{tdt}' and typ='{typ}'"
    if typ == 'CashHour':
        tm = "15:15:00"
        sql = f"select sym,dt from tblyahoo where sym='{sym}' and dt='{tdt}' and tm='{tm}' and typ='{typ}'"
    if sql != '':
        #print(sql)
        res,data1 = pConf.getDataCon(sql,con)
        if len(data1) > 0 :
            #pass
            print("data exists for ",sym,tdt)
            return True
        else:
            return False
    return False

def getKiteData(typ,symlist,fdt,tdt,intv,cont,oi):
    print("")
    con = pConf.getMSCon()
    sqcon = pConf.GetSQALCCon('Local')
    fdt1 = fdt.strftime("%Y-%m-%d")
    tdt1 = tdt.strftime("%Y-%m-%d")
    tm1 = tdt.strftime("%H:%M:00")

    okite=ks.setKite()
    #symlist = ['NFO:RELIANCE21OCTFUT']
    #print(symlist)
    #print(len(symlist))
    #exit(1)
    for sl in symlist:
        sym=sl['sym']
        d_sym=sl['cont']
        if KiteDataExists(con,typ,sym,d_sym,tdt1,tm1):
            continue
        sql=f"delete from tblyahoo where sym='{sym}' and cnt='{d_sym}' and typ='{typ}'"
        #print(sql)
        #exit(1)
        pConf.exeSQLCon(sql, con)
        dl = ks.getHistData(okite, d_sym, fdt1, tdt1, intv, cont, oi)
        #print(dl)
        #exit(1)
        #print()
        if len(dl)>0:
            df=ProcessHistDataDf(dl,sym,d_sym,intv)
            df['cnt'] = d_sym
            df['typ'] = typ
            df.reset_index(inplace=True)
            df.rename(columns={'open': 'opn', 'close': 'cls', 'volume': 'vol', 'date': 'dt'}, inplace=True)
            del df['sno']
            df.set_index('dt', inplace=True)
            df.to_sql('tblyahoo', sqcon, if_exists='append')
            print("data appended for ",sym,d_sym)
        else:
            print("No Data Fetched for ",sym,d_sym)
        #exit(1)
    #for s in symlist:

def getDataCashEOD():
    typ="CashDay"
    fdt=datetime.datetime(2021, 1, 1)
    tdt=datetime.datetime.today()
    intv="day"
    cont = 0
    oi = 0
    #print("Start 1", datetime.datetime.today().strftime('%H-%M-%f'))
    #symlist=utsrv.getCashSymbols("FO")
    #getKiteData(typ, symlist, fdt, tdt, intv, cont, oi)
    #print("End 1", datetime.datetime.today().strftime('%H-%M-%f'))
    #print(symlist)
    #exit(1)
    #below code is to get data for one instrument
    """
    symlist=[]
    dct={}
    dct['sym']='BANKNIFTY'
    dct['cont'] = 'NSE:NIFTY BANK'  #NIFTY 50
    symlist.append(dct)
    getKiteData(typ,symlist,fdt,tdt,intv,cont,oi)
    """

def getDataCashHour():
    typ="CashHour"
    fdt=datetime.datetime(2021, 10, 1)
    tdt=datetime.datetime.today()
    intv="60minute"
    cont = 0
    oi = 0
    symlist = utsrv.getCashSymbols("FO")
    getKiteData(typ,symlist,fdt,tdt,intv,cont,oi)
    """
    symlist=[]
    dct={}
    dct['sym']='NIFTY'
    dct['cont'] = 'NSE:NIFTY 50'  #NIFTY 50
    symlist.append(dct)
    getKiteData(typ,symlist,fdt,tdt,intv,cont,oi)
    """


def getDataFutEOD():

    typ="FutDay"
    fdt=datetime.datetime(2021, 1, 1)
    tdt=datetime.datetime.today()
    intv="day"
    cont = 1
    oi = 0
    symlist = utsrv.getFOSymbol("Fut","CurMonth")
    getKiteData(typ,symlist,fdt,tdt,intv,cont,oi)

def getDataFutHour():

    typ="FutHour"
    fdt=datetime.datetime(2021, 10, 1)
    tdt=datetime.datetime.today()
    intv="60minute"
    cont = 1
    oi = 0
    symlist = utsrv.getFOSymbol("B30","Fut", "CurMonth")
    #print(symlist)
    #exit(1)
    getKiteData(typ,symlist,fdt,tdt,intv,cont,oi)

def getOpt15Min():
    print("Start", datetime.datetime.today().strftime('%H-%M-%f'))
    symlist=getOptExp1List_All()
    #symlist=[{'cont': 'NFO:WIPRO21OCT660PE', 'sym': 'WIPRO'}, {'cont': 'NFO:UPL21OCT690PE', 'sym': 'UPL'}, {'cont': 'NFO:TATASTEEL21OCT1280PE', 'sym': 'TATASTEEL'}, {'cont': 'NFO:TATACONSUM21OCT780PE', 'sym': 'TATACONSUM'}, {'cont': 'NFO:NTPC21OCT143PE', 'sym': 'NTPC'}, {'cont': 'NFO:NESTLEIND21OCT18600PE', 'sym': 'NESTLEIND'}, {'cont': 'NFO:M&M21OCT890PE', 'sym': 'M&M'}, {'cont': 'NFO:KOTAKBANK21OCT2520CE', 'sym': 'KOTAKBANK'}, {'cont': 'NFO:HINDUNILVR21OCT2440PE', 'sym': 'HINDUNILVR'}, {'cont': 'NFO:HINDALCO21OCT470PE', 'sym': 'HINDALCO'}, {'cont': 'NFO:HEROMOTOCO21OCT2680PE', 'sym': 'HEROMOTOCO'}, {'cont': 'NFO:HDFCLIFE21OCT680PE', 'sym': 'HDFCLIFE'}, {'cont': 'NFO:HCLTECH21OCT1160PE', 'sym': 'HCLTECH'}, {'cont': 'NFO:EICHERMOT21OCT2560PE', 'sym': 'EICHERMOT'}, {'cont': 'NFO:DRREDDY21OCT4650PE', 'sym': 'DRREDDY'}, {'cont': 'NFO:DIVISLAB21OCT4950PE', 'sym': 'DIVISLAB'}, {'cont': 'NFO:CIPLA21OCT900PE', 'sym': 'CIPLA'}, {'cont': 'NFO:BRITANNIA21OCT3620PE', 'sym': 'BRITANNIA'}, {'cont': 'NFO:ASIANPAINT21OCT2900PE', 'sym': 'ASIANPAINT'}, {'cont': 'NFO:ADANIPORTS21OCT750PE', 'sym': 'ADANIPORTS'}, {'cont': 'NFO:INFY21OCT1700PE', 'sym': 'INFY'}, {'cont': 'NFO:TCS21OCT3480PE', 'sym': 'TCS'}, {'cont': 'NFO:HDFC21OCT3400CE', 'sym': 'HDFC'}, {'cont': 'NFO:COALINDIA21OCT172.5PE', 'sym': 'COALINDIA'}, {'cont': 'NFO:MARUTI21OCT7250PE', 'sym': 'MARUTI'}, {'cont': 'NFO:ICICIBANK21OCT910CE', 'sym': 'ICICIBANK'}, {'cont': 'NFO:ITC21OCT233PE', 'sym': 'ITC'}, {'cont': 'NFO:RELIANCE21OCT2600PE', 'sym': 'RELIANCE'}]
    typ="Opt15min"
    fdt=datetime.datetime(2021, 10, 15)
    tdt=datetime.datetime.today()
    intv="15minute"
    cont = 0
    oi = 0
    getKiteData(typ,symlist,fdt,tdt,intv,cont,oi)
    print("End",datetime.datetime.today().strftime('%H-%M-%f'))

def getStrike(con,sym,dt1,opt_typ,cond,ltp,ord_typ):
    sql = f"select strike_pr from tblnsefo where symbol='{sym}' and expiry_dt='{dt1}' and strike_pr{cond}{ltp} "
    sql = sql + f" and OPTION_TYP='{opt_typ}' order by strike_pr {ord_typ} limit 1"
    #print(sql)
    #exit(1)
    res, data = pConf.getDataCon(sql, con)
    stk = str(data[0]['strike_pr']).replace(".00", "")
    #print(sym, cnt, ltp, opt_typ, stk)
    if "." in stk and stk[-1] == '0':
        stk = stk[0:len(stk) - 1]
    return stk
def getOptExp1List_All():

    import json
    okite=ks.setKite()
    #get option data for 15 minute chart
    con=pConf.getMSCon()
    dt_val = utsrv.getKeyData('fo_exp_dt')
    print(dt_val)
    exp_dt = json.loads(dt_val)['curMonth']
    dt = datetime.datetime.strptime(exp_dt, "%d-%b-%y")
    dt1=datetime.datetime.strftime(dt,"%d-%b-%Y")
    exp1 = datetime.datetime.strftime(dt,"%y%b").upper()
    print(dt)

    symlist = utsrv.getCashSymbols('B30')
    cntlist=[]
    for sym in symlist:
        cnt=sym['cont']
        cntlist.append(cnt)
    last_cmp = ks.getKiteQuoteLtp(cntlist)
    print(last_cmp)
    slist=[]
    for d in symlist:
        opt_typ = ""
        cond = ""
        sym=d['sym']
        cnt = d['cont']
        #print(cnt)
        #exit(1)
        inst = last_cmp[cnt]['instrument_token']
        ltp = last_cmp[cnt]['last_price']
        #Call Contract
        opt_typ ="CE"
        cond =">"
        ord_typ = ''

        stk=getStrike(con,sym,dt1,opt_typ,cond,ltp,ord_typ)
        opt_sym="NFO:"+sym+exp1+str(stk).strip()+opt_typ
        dct={}
        dct['cont'] = opt_sym
        dct['sym'] = sym
        slist.append(dct)

        opt_typ ="PE"
        cond ="<"
        ord_typ = 'desc'
        stk=getStrike(con,sym,dt1,opt_typ,cond,ltp,ord_typ)
        opt_sym="NFO:"+sym+exp1+str(stk).strip()+opt_typ
        dct={}
        dct['cont'] = opt_sym
        dct['sym'] = sym
        slist.append(dct)
        #'exit(1)
    print(slist)
    return slist

def getOptExp1List():
    import json
    okite=ks.setKite()
    #get option data for 15 minute chart

    dt_val = utsrv.getKeyData('fo_exp_dt')
    print(dt_val)
    exp_dt = json.loads(dt_val)['curMonth']
    dt = datetime.datetime.strptime(exp_dt, "%d-%b-%y")
    dt1=datetime.datetime.strftime(dt,"%d-%b-%Y")
    exp1 = datetime.datetime.strftime(dt,"%y%b").upper()
    print(dt)

    #sql = "select sym,rsi,cls from tblyahoo where typ='FutHour' and dt='2021-10-26' and tm='15:15:00' and (rsi<=40 or rsi>=60) order by id desc"
    sql = "select sym,rsi,cls from tblyahoo where typ='FutHour' and dt='2021-10-26' and tm='10:15:00' and (rsi<=40 or rsi>=60) order by id desc"
    #sql = "select sym,rsi from tblyahoo where typ='FutHour' and dt='2021-10-21' and tm='15:15:00'"
    con = pConf.getMSCon()
    res,data1 = pConf.getDataCon(sql,con)
    #print(data1)
    #exit(1)
    slist=[]


    for d in data1:
        opt_typ = ""
        cond = ""
        sym=d['sym']
        rsi=float(d['rsi'])
        ltp =float(d['cls'])
        ord_typ = ''
        if rsi >= 60:
            opt_typ="CE"
            cond=">="
        if rsi <= 40:
            opt_typ = "PE"
            cond = "<="
            ord_typ='desc'
        #print(sym)
        c_sym="NSE:"+sym
        ltp_k = okite.ltp(c_sym)
        inst = ltp_k[c_sym]['instrument_token']
        #ltp = ltp_k[c_sym]['last_price']

        #print(ltp,inst)
        #get the strike pri

        sql = f"select strike_pr from tblnsefo where symbol='{sym}' and expiry_dt='{dt1}' and strike_pr{cond}{ltp} "
        sql = sql + f" and OPTION_TYP='{opt_typ}' order by strike_pr {ord_typ} limit 1"
        #print(sql)
        res,data = pConf.getDataCon(sql,con)

        #exit(1)
        stk=str(data[0]['strike_pr']).replace(".00","")
        print(sym, c_sym,ltp,opt_typ,stk)
        if "." in stk and stk[-1]=='0':
           stk = stk[0:len(stk)-1]

        opt_sym="NFO:"+sym+exp1+str(stk).strip()+opt_typ
        dct={}
        dct['cont'] = opt_sym
        dct['sym'] = sym
        slist.append(dct)
        #'exit(1)
    #print(slist)
    return slist

if __name__ == "__main__":
    
    #getDataCashEOD()
    #getDataCashHour()
    #getDataFutHour()

    #l=getOptExp1List()
    #print(l)
    #getOptExp1List_All()
    #getOpt15Min()

    exit(1)
    #print(getYahooDataWeb())
    #updateTodayQuotes('2021-10-20')

    start = datetime.datetime(2020, 1, 1)
    end = datetime.datetime.today()
    df = getYahooData('RELIANCE.NS', start, end)
    print(df.tail())
    getYahooDataRange()


