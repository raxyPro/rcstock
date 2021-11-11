#data download and service

# 22-Aug-21 - Yahoo Library Not Working
# pip install StockStats
# https://www.sqlitetutorial.net/sqlite-string-functions/
# https://pythondata.com/stockstats-python-module-various-stock-market-statistics-indicators/
# https://www.youtube.com/watch?v=2BrpKpWwT2A
# https://www.youtube.com/watch?v=0e-lsstqCdY
# https://www.youtube.com/watch?v=QAkOnV1-lIg
# import hs_pattern as hs
from datetime import datetime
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


def Check4TradeAlert():
    f = r'C:\Users\Rampal\Dropbox\AppDev\Projects\rcpro.in\app\Option_Multiplier_DashBoard.xls'
    df = pd.read_excel(f, index_col=0, sheet_name='TodayTrade')
    df = df.sort_values(by=['cont'], ascending=True)
    cnt = df['cont']
    type(cnt)
    syms = []
    for c in cnt:
        syms.append(c)
    # print(syms)
    kite = ks.setKite()
    # kite.ltp('NFO:ASHOKLEY21NOV147.5CE')
    # kite.ltp(syms)
    dct_alert = {}
    dct_email = {}
    lst_op = ['AMBUJACEM21NOV420CE', 'MARUTI21NOV7700CE', 'SAIL21NOV125CE', 'ULTRACEMCO21NOV7500CE',
              'VOLTAS21NOV1240CE', 'TITAN21NOV2500CE']


    while (True):

        # cmps=ks.getKiteQuoteLtp(syms)
        # print(cmps)
        cmps=kite.quote(syms)
        #print(cmps)
        #exit(1)

        time_now = datetime.today()
        hr = time_now.hour
        time_now = time_now.strftime("%H %M %S")
        print(f"looping... {time_now}")

        df['remk'] = ''
        for i in (range(len(df))):
            rw = df.loc[df.index[i]]
            cont = rw.cont
            e = rw.entry
            t = rw.target
            s = rw.sl
            ltp = 0
            if e == 0:
                continue
            if cont not in cmps:
                print("ltp Not Found for ", cont, ltp)
                continue
            # ltp = cmps[cont]['last_price']
            ltp = cmps[cont]['ohlc']['high']  # if high crosses means the trade was triggered during the day
            r = ''
            if ltp >= e:
                r = "Entry Triggered"
                if cont not in dct_alert:
                    if cont not in lst_op:
                        dct_alert[cont] = f'Entry Triggered for {cont} at {time_now} entry {e} ltp {ltp}'
            if ltp >= t:
                r = r + 'Target Triggered'
            if ltp <= s:
                if cont not in dct_alert:
                    if cont in lst_op:
                        dct_alert[cont] = f'SL Triggered for {cont} at {time_now}'
                pass
            df.at[df.index[i], 'cmp'] = ltp
            df.at[df.index[i], 'remk'] = r

        # print(cont,e,ltp,r)
        # for d in dct_alert:
        #    print(dct_alert[d])
        # break

        # df.sort_values(by='remk',ascending=False)
        for d in dct_alert:
            s1 = f'Option Multiplier Alert {d}'
            m1 = dct_alert[d]
            if d not in dct_email:
                # SU.sendEmail(s1,m1)
                dct_email[d] = f'Email Sent for {d} at {time_now}'
            else:
                print(f'Email Already Sent for {d}')
        time.sleep(5)
        break
        if hr <= 8 or hr >= 16:
            print("Loop Broken at ", time_now)
            break


def getStrikeStr(stk):
    stk_str = str(stk).replace(".00", "")
    stk_str = str(stk).replace(".0", "")
    # print(sym, cnt, ltp, opt_typ, stk)
    if "." in stk_str and stk_str[-1] == '0' :
        stk_str = stk_str[0:len(stk_str) - 1]
    return stk_str

def myround(x, prec=2, base=.05):
  return round(base * round(float(x)/base),prec)


class clsOMTrade:
    con=object()
    sym = ""
    expdt = ""
    eym= ""

    lst_dt=[]
    lst_dt_1 = []
    st_call = st_put = 0.00
    lot = stk_fact = 0
    trd_date = ''
    lstt=[]
    def __init__(self):
        self.con = pConf.getMSCon()
        self.lst_dt=['2021-11-10','2021-11-09','2021-11-08']
        self.lst_dt_1 = ['10-Nov-2021','09-Nov-2021','08-Nov-2021']
        self.exp_dt='25-Nov-2021'
        self.eym = '21NOV'
    def gethl(self):
        sql = f"select max(high) as max,min(low) as min from tblyahoo where typ='CashDay' and sym='{self.sym}' and (dt='{self.lst_dt[0]}' or dt='{self.lst_dt[1]}' or dt='{self.lst_dt[2]}') order by dt desc"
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
        sql = f"select nseCode,lot from tblstockmaster where nseCode='{self.sym}'"
        #print(sql)
        res,data1=pConf.getDataCon(sql,self.con)
        #print(data1)
        lot = data1[0]['lot']
        print("lot", lot)
        return lot


    def getStrikeFactor(self,hh1):
        # get strike factor
        sql = f"select symbol,strike_pr from tblnsefo where symbol='{self.sym}' and option_typ='CE' and expiry_dt='{self.exp_dt}' and strike_pr>'{hh1}' order by timestamp desc,strike_pr limit 2"
        #print(sql)
        res,data1=pConf.getDataCon(sql,self.con)
        stk1=data1[0]['strike_pr']
        stk2 = data1[1]['strike_pr']
        stk = stk2-stk1
        print("Strike Factor", stk)
        return stk


    def getStrikeCall(self,hh1):
        call_stks ={}
        call_stks={'VOLTAS':1240,'MARUTI':7700,'ULTRACEMCO':7500,'TITAN':2500,'AMBUJACEM':420,'LT':860,'MINDTREE':5000,'ADANIENT':1700} #These are generally open positions

        sql = f"select symbol,strike_pr,open_int from tblnsefo where symbol='{self.sym}' and option_typ='CE' and expiry_dt='{self.exp_dt}' and strike_pr>'{hh1}' order by timestamp desc,strike_pr limit 5"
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

        if self.sym in call_stks:
            st_call= call_stks[self.sym]

        print("Call Strike", st_call)
        return st_call

    def getStrikePut(self,ll1):
        put_stks = {'JINDALSTEL': 400}
        #put_stks = {'VOLTAS': 1100,'AUROPHARMA':650}


        sql = f"select symbol,strike_pr,open_int from tblnsefo where symbol='{self.sym}' and option_typ='PE' and expiry_dt='{self.exp_dt}' and strike_pr<'{ll1}' order by timestamp desc,strike_pr desc limit 5"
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

        if self.sym in put_stks:
            st_put= put_stks[self.sym]

        print("Put Strike", st_put)
        return st_put

    def gethl_call(self,st_call):
        sql = f"select max(high) as max, min(low) as min from tblnsefo where symbol='{self.sym}' and option_typ='CE' and expiry_dt='{self.exp_dt}' and strike_pr='{st_call}' "
        sql = sql + f" and (timestamp ='{self.lst_dt_1[0]}' or timestamp ='{self.lst_dt_1[1]}' or timestamp='{self.lst_dt_1[2]}') order by timestamp"
        res,data1=pConf.getDataCon(sql,self.con)

        #print(sql)
        #print(data1)
        #exit(1)
        try:
            c_hh=float(data1[0]['max'])
            c_ll = float(data1[0]['min'])
        except Exception as e:
            c_hh=0
            c_ll= 0
        print("Call High",c_hh)
        print("Call Low", c_ll)
        return c_hh, c_ll

    def gethl_put(self,st_put):
        sql = f"select max(high) as max, min(low) as min from tblnsefo where symbol='{self.sym}' and option_typ='PE' and expiry_dt='{self.exp_dt}' and strike_pr='{st_put}' "
        sql = sql + f" and (timestamp ='{self.lst_dt_1[0]}' or timestamp ='{self.lst_dt_1[1]}' or timestamp='{self.lst_dt_1[2]}') order by timestamp"
        #print(sql)
        res,data1=pConf.getDataCon(sql,self.con)
        #print(data1)
        try:

            p_hh=float(data1[0]['max'])
            p_ll = float(data1[0]['min'])
        except Exception as e:
            p_hh=0
            p_ll= 0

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
        dtrd['dt'] = self.trd_date
        dtrd['sym']=self.sym
        dtrd['cont'] = "NFO:"+self.sym+self.eym+getStrikeStr(st_call)+"CE"
        dtrd['action'] = "Buy"
        dtrd['entry']  = ent_call
        dtrd['cap'] = ent_call * self.lot
        dtrd['lot'] = self.lot
        dtrd['target'] = tget_call
        dtrd['sl'] = sl_call
        lstt.append(dtrd)
        dtrd={}
        dtrd['dt'] = self.trd_date
        dtrd['sym']=self.sym
        dtrd['cont'] = "NFO:"+self.sym+self.eym+getStrikeStr(st_put)+"PE"
        dtrd['action'] = "Buy"
        dtrd['entry']  = ent_put
        dtrd['cap'] = ent_put * self.lot
        dtrd['lot'] = self.lot
        dtrd['target'] = tget_put
        dtrd['sl'] = sl_put
        lstt.append(dtrd)
        self.lstt = lstt

    def saveTrade(self):
        sql = ""
        #append record to database

def calOM():
    cols = ['dt', 'sym', 'cont', 'action', 'entry', 'lot', 'cap', 'target', 'sl', 'remark']
    dft = pd.DataFrame(columns=cols)
    # print(dft)
    # exit(1)

    syms = ['ASHOKLEY', 'AUROPHARMA', 'DLF', 'HINDPETRO', 'JUBLFOOD', 'L&TFH', 'MINDTREE', 'RBLBANK', 'TATAMOTORS',
            'TECHM', 'TITAN', 'VOLTAS']
    # syms = ['ASHOKLEY', 'AUROPHARMA','DLF']
    # read XL and get the sym list
    f = r'C:\Users\Rampal\Dropbox\AppDev\Projects\rcpro.in\app\Option_Multiplier_DashBoard.xls'
    df = pd.read_excel(f, index_col=0)
    print(df.columns)

    syms = []
    for i in range(len(df)):
        rw = df.loc[df.index[i]]
        sym = rw.Scrip
        calc1 = rw.Calc1
        if calc1 == "Yes":
            syms.append(sym)

    print(syms)
    # exit(1)
    # syms=['LT']
    for sym in syms:
        print(sym)
        om = clsOMTrade()
        om.sym = sym
        om.trd_date = '11-Nov-21'
        om.calcTrade()
        om.saveTrade()
        lstt = om.lstt
        dft = dft.append(lstt)
    # df.index = range(1, len(df)+1, 1)

    dft.to_excel('om_order.xlsx')




if __name__=="__main__":
    calOM()