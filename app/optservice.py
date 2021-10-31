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


def getStrikeStr(stk):
    stk_str = str(stk).replace(".00", "")
    # print(sym, cnt, ltp, opt_typ, stk)
    if "." in stk_str and stk_str[-1] == '0':
        stk_str = stk_str[0:len(stk_str) - 1]
    return stk_str

def myround(x, prec=2, base=.05):
  return round(base * round(float(x)/base),prec)

class clsOMTrade:
    con=object()
    sym = expdt = eym= ""

    lst_dt=[]
    lst_dt_1 = []
    st_call = st_put = 0.00
    lot = stk_fact = 0
    trd_date = ''
    lstt=[]
    def __init__(self):
        self.con = pConf.getMSCon()
        self.lst_dt=['2021-10-29','2021-10-28','2021-10-27']
        self.lst_dt_1 = ['29-Oct-2021', '28-Oct-2021', '27-Oct-2021']
        self.exp_dt='25-Nov-2021'
        self.eym = '21NOV'
    def gethl(self):

        sql = f"select max(high) as max,min(low) as min from tblyahoo where typ='CashDay' and sym='{sym}' and (dt='{self.lst_dt[0]}' or dt='{self.lst_dt[1]}' or dt='{self.lst_dt[2]}') order by dt desc"
        #print(sql)
        res,data1=pConf.getDataCon(sql,self.con)
        #print(data1)
        hh=float(data1[0]['max'])
        ll = float(data1[0]['min'])
        print("3 Day HH", hh)
        print("3 Day LL", ll)
        #hh1 =hh * (1+.01)
        #ll1 = ll * (1 - .01)

        hh1 = myround(hh + (hh * .01))
        ll1 = myround(ll - (ll * .01))

        print("3 Day HH + 1%", hh1)
        print("3 Day LL - 1%", ll1)
        return hh,ll,hh1,ll1


    def getLot(self):
        sql = f"select nseCode,lot from tblstockmaster where nseCode='{sym}'"
        #print(sql)
        res,data1=pConf.getDataCon(sql,self.con)
        #print(data1)
        lot = data1[0]['lot']
        print("lot", lot)
        return lot


    def getStrikeFactor(self,hh1):
        # get strike factor
        sql = f"select symbol,strike_pr from tblnsefo where symbol='{sym}' and option_typ='CE' and expiry_dt='{self.exp_dt}' and strike_pr>'{hh1}' order by timestamp desc,strike_pr limit 2"
        #print(sql)
        res,data1=pConf.getDataCon(sql,self.con)
        stk1=data1[0]['strike_pr']
        stk2 = data1[1]['strike_pr']
        stk = stk2-stk1
        print("Strike Factor", stk)
        return stk


    def getStrikeCall(self,hh1):
        call_stks={'VOLTAS':1200,'TITAN':2500,'LT':1860}

        sql = f"select symbol,strike_pr,open_int from tblnsefo where symbol='{sym}' and option_typ='CE' and expiry_dt='{self.exp_dt}' and strike_pr>'{hh1}' order by timestamp desc,strike_pr limit 5"
        #print(sql)
        #print(data1)
        res,data1=pConf.getDataCon(sql,self.con)

        st_call=0
        for i in range(0,4):
            st_call=float(data1[i]['strike_pr'])
            oi=int(data1[i]['open_int'])
            oi_lot = oi/self.lot
            #print(st_call, oi_lot)
            if oi_lot>=70:
                break

        if sym in call_stks:
            st_call= call_stks[sym]

        print("Call Strike", st_call)
        return st_call

    def getStrikePut(self,ll1):
        put_stks = {'VOLTAS': 1100,'AUROPHARMA':650}


        sql = f"select symbol,strike_pr,open_int from tblnsefo where symbol='{sym}' and option_typ='PE' and expiry_dt='{self.exp_dt}' and strike_pr<'{ll1}' order by timestamp desc,strike_pr desc limit 5"
        #print(sql)
        res,data1=pConf.getDataCon(sql,self.con)
        #print(data1)
        st_put = 0
        for i in range(0,4):
            st_put=float(data1[i]['strike_pr'])
            oi=int(data1[i]['open_int'])
            oi_lot = oi/self.lot
            #print(st,oi_lot)
            if oi_lot>=70:
                break

        if sym in put_stks:
            st_put= put_stks[sym]

        print("Put Strike", st_put)
        return st_put

    def gethl_call(self,st_call):
        sql = f"select max(high) as max, min(low) as min from tblnsefo where symbol='{sym}' and option_typ='CE' and expiry_dt='{self.exp_dt}' and strike_pr='{st_call}' "
        sql = sql + f" and (timestamp ='{self.lst_dt_1[0]}' or timestamp ='{self.lst_dt_1[1]}' or timestamp='{self.lst_dt_1[2]}') order by timestamp"
        res,data1=pConf.getDataCon(sql,self.con)
        #print(sql)
        #print(data1)
        #exit(1)

        c_hh=float(data1[0]['max'])
        c_ll = float(data1[0]['min'])
        print("Call High",c_hh)
        print("Call Low", c_ll)
        return c_hh, c_ll

    def gethl_put(self,st_put):
        sql = f"select max(high) as max, min(low) as min from tblnsefo where symbol='{sym}' and option_typ='PE' and expiry_dt='{self.exp_dt}' and strike_pr='{st_put}' "
        sql = sql + f" and (timestamp ='{self.lst_dt_1[0]}' or timestamp ='{self.lst_dt_1[1]}' or timestamp='{self.lst_dt_1[2]}') order by timestamp"
        #print(sql)
        res,data1=pConf.getDataCon(sql,self.con)
        #print(data1)
        p_hh=float(data1[0]['max'])
        p_ll = float(data1[0]['min'])
        print("Put High",p_hh)
        print("Put Low", p_ll)
        return p_hh,p_ll
    #********************************************** Main Process

    def calcTrade(self):

        #calculate for ashimita patel trading system
        # step 1 get the three day data
        hh,ll,hh1,ll1 = self.gethl()
        # step 2 get the lot and strike factor
        self.lot = self.getLot()
        self.getStrikeFactor(hh1)
        st_call = self.getStrikeCall(hh1)
        st_put = self.getStrikePut(ll1)


        #gather 3 days data for call and put
        c_hh,c_ll = self.gethl_call (st_call)
        p_hh, p_ll = self.gethl_put(st_put)

        ent_call = myround(c_hh + (c_hh*.1))
        sl_e1 = myround(ent_call - (st_call * .02))
        sl_e2 = myround(c_ll - (c_ll * .15))
        sl_call = max(sl_e1,sl_e2)
        tget_call = ent_call + (st_call * .02)

        ent_put = myround(p_hh + (p_hh * .1))
        sl1 = myround(ent_put - (st_put * .02))
        sl2 = myround(p_ll - (p_ll * .15))
        sl_put = max(sl1,sl2)
        tget_put = ent_put + (st_put * .02)


        print("Call Entry, Target, SL",ent_call,sl_call,tget_call)
        print("Put Entry, Target, SL", ent_put, sl_put, tget_put)



        lstt=[]
        dtrd={}
        dtrd['sym']=sym
        dtrd['cont'] = "NFO:"+sym+self.eym+getStrikeStr(st_call)+"CE"
        dtrd['action'] = "Buy"
        dtrd['entry']  = ent_call
        dtrd['target'] = tget_call
        dtrd['sl'] = sl_call
        lstt.append(dtrd)
        dtrd={}
        dtrd['sym']=sym
        dtrd['cont'] = "NFO:"+sym+self.eym+getStrikeStr(st_put)+"PE"
        dtrd['action'] = "Buy"
        dtrd['entry']  = ent_put
        dtrd['target'] = tget_put
        dtrd['sl'] = sl_put
        lstt.append(dtrd)
        self.lstt = lstt


        #append record to database


if __name__=="__main__":
    cols=['sym','cont','action','entry','target','sl','remark']
    dft = pd.DataFrame(columns=cols)
    #print(dft)
    #exit(1)

    syms=['ASHOKLEY','AUROPHARMA','DLF','HINDPETRO','JUBLFOOD','L&TFH','MINDTREE','RBLBANK','TATAMOTORS','TECHM','TITAN','VOLTAS']
    syms = ['ASHOKLEY', 'AUROPHARMA']

    for sym in syms:
        om = clsOMTrade()
        om.sym = sym
        om.trd_date='01-Nov-21'
        om.calcTrade()
        lstt=om.lstt
        dft=dft.append(lstt)
    print(dft)
