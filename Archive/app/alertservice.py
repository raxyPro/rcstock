import DirConfig as DC
from datetime import datetime
import pandas as pd
import numpy as np

import pandas_datareader.data as web
import pystock_conf as pConf
import time
import matplotlib.pyplot as plt
import yfinance as yf
from pandas._libs.tslibs.parsing import tzoffset

import utilservice as utsrv
import kiteservice as ks
import ServiceUtil as SU

def SaveAlert2DB(sym,cont,typ,sub,mesg):
    sql = ""
def genRSI80Alert():
    f = r'C:\Users\Rampal\Dropbox\InvestingTrading\keystocks.xls'
    df = pd.read_excel(f, index_col=0, sheet_name='RSI80')

    df['sno'] = range(0,len(df))
    df['cont'] = "NSE:" +df['Stock']
    df.set_index(keys=['sno'],inplace=True,append=True)
    df['Alert'] = df['Alert'].fillna(0)

    #print(df)
    #exit(1)
    stk = df['cont']
    syms = []
    for s in stk:
        syms.append(s)
    #print(syms)
    #exit(1)
    kite = ks.setKite()
    cmps = kite.quote(syms)
    #print(cmps)

    con = pConf.getMSCon()
    for i in (range(len(df))):
        rw = df.loc[df.index[i]]
        sym = rw.Stock
        cont = rw.cont
        alert = rw.Alert
        #print(cont)
        ltp_h = cmps[cont]['ohlc']['high']  # if high crosses means the trade was triggered during the day
        if cont not in cmps:
            print("quote not found for ", cont)
        else:
            #print("quote found for ", cont)
            pass

        if alert != 0 and ltp_h>=alert:
            print(sym,alert,ltp_h,"alert Triggered for RSI 80")
            akey = "RSI80"
            typ = "Entry Alert"
            dt = datetime.today().strftime("%Y-%m-%d")
            tm = datetime.today().strftime("%H %M %S")
            print(dt,tm)
            sub = f"RSI 80 Buy Alert for {sym}"
            mesg = f"RSI 80 Buy Alert for {sym} alert price {alert} and ltp_h {ltp_h}"
            sql = f"select * from tblalertlog where sym='{sym}' and alertkey='{akey}' and dt='{dt}'"
            res, data = pConf.getDataCon(sql, con)
            if not data:
                sql = f"insert into tblalertlog(sym,alertkey,catg,dt,tm,sub,mesg) values ('{sym}','{akey}','{typ}','{dt}','{tm}','{sub}','{mesg}')"
                pConf.exeSQL(sql)
                print("data inserted ",sql)


def genOMAlert():
    f = r'C:\Users\Rampal\Dropbox\AppDev\Projects\rcpro.in\app\Option_Multiplier_DashBoard.xls'
    df = pd.read_excel(f, index_col=0, sheet_name='TodayTrade')

    #get the Open Positions
    #code not required - as added a column in excel itself
    #f1 = r'C:\Users\Rampal\Dropbox\InvestingTrading\OpenPos.xls'
    #df1 = pd.read_excel(f1, index_col=0, sheet_name='TradePos')

    #df1 = df1[(df1.Rec =='OM') & (df1.Status != 'Close')]
    #df1['cont'] = df1['SYMBOL']  + df1['Expiry']+df1['Contract']
    #df1['cont'] = 'NFO:' + df1['cont'].apply(lambda x: x.replace("E-",""))
    #print(df1['cont'])

    cols = ['sym', 'alertkey', 'catg', 'dt', 'tm', 'mesg', 'email', 'push']
    dfa = pd.DataFrame(columns=cols)
    #rw=df1.loc[df1['cont'] == 'JINDALSTEL21NOV400PE']

    #print(len(rw))
    #print(rw.cont)
    #exit(1)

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
    #lst_op = ['AMBUJACEM21NOV420CE', 'MARUTI21NOV7700CE', 'SAIL21NOV125CE', 'ULTRACEMCO21NOV7500CE',              'VOLTAS21NOV1240CE', 'TITAN21NOV2500CE']
    # cmps=ks.getKiteQuoteLtp(syms)
    # print(cmps)
    cmps=kite.quote(syms)
    #print(cmps)
    #exit(1)

    time_now = datetime.today().strftime("%H %M %S")
    m=(f"Started Processing Alert... {time_now}")
    lret = "<table>"
    lret = lret + f"<tr><td>{m}</td></tr>"


    df['remk'] = ''
    lsta = []
    #print(df)
    for i in (range(len(df))):

        rw = df.loc[df.index[i]]
        sym = rw.sym
        cont = rw.cont
        e = rw.entry
        t = rw.target
        s = rw.sl
        op = rw.OpenPos
        ltp = 0
        ltp_h = 0
        ltp_l = 0
        if e == 0:
            continue
        if cont not in cmps:
            print("ltp Not Found for ", cont)
            continue

        ltp_h = cmps[cont]['ohlc']['high']  # if high crosses means the trade was triggered during the day
        ltp_l = cmps[cont]['ohlc']['low']  # if high crosses means the trade was triggered during the day
        #ltp = cmps[cont]['ohlc']['close']
        ltp = cmps[cont]['last_price']
        print(cont,e,t,s,ltp)
        r = ''
        dct_alert = {}
        dct_alert['sym'] = sym
        dct_alert['alertkey'] = cont
        dct_alert['dt'] = datetime.today().strftime("%Y-%m-%d")
        dct_alert['tm'] = datetime.today().strftime("%H-%M-%S")
        if ltp >= e:
            #print("Entry Triggered",cont)
            sub = f'{cont} Entry Alert'
            mesg=f'Entry Triggered for {cont} at {time_now} entry {e} ltp {ltp_h}'
            dct_alert['typ'] = 'Entry Alert'
            dct_alert['mesg'] = mesg
            dct_alert['sub'] = sub
            lsta.append(dct_alert)
        if ltp >= t:
            #print("Target Triggered",cont)
            sub = f'{cont} Entry Alert'
            mesg=f'Target Achieved for {cont} at {time_now} entry {e} ltp {ltp_h}'
            dct_alert['typ'] = 'Target Alert'
            dct_alert['mesg'] = mesg
            dct_alert['sub'] = sub
            lsta.append(dct_alert)
        if ltp <= s:
            cond=f'cont == "{cont}" '
            #print(cond)
            if op=="Yes":
                sub = f'{cont} SL Alert'
                mesg = f'SL Triggered for {cont} at {time_now} entry {e} ltp {ltp_l}'
                dct_alert['typ'] = 'SL Alert'
                dct_alert['mesg'] = mesg
                dct_alert['sub'] = sub
                lsta.append(dct_alert)

    con = pConf.getMSCon()
    for l in lsta:
        #print(l)

        sym = l['sym']
        akey = l['alertkey']
        typ = l['typ']
        dt = l['dt']
        tm = l['tm']
        sub = l['sub']
        mesg = l['mesg']

        sql = f"select * from tblalertlog where sym='{sym}' and alertkey='{akey}'"
        res,data = pConf.getDataCon(sql,con)
        if not data:
            sql = f"insert into tblalertlog(sym,alertkey,catg,dt,tm,sub,mesg) values ('{sym}','{akey}','{typ}','{dt}','{tm}','{sub}','{mesg}')"
            pConf.exeSQL(sql)

    #today_dt = dt
def processAlert():
    dt = datetime.today().strftime("%Y-%m-%d")
    con=pConf.getMSCon()
    sql = f"select * from  tblalertlog where dt='{dt}'"
    res,data = pConf.getDataCon(sql,con)
    print(data)
    #exit(1)
    lret="<table>"
    for d in data:
        id = d['id']
        e = d['email']
        p = d['push']
        s = d['sub']
        m = d['mesg']
        if e == '':
            SU.sendEmail(s,m)
            m = f'email alert sent {s} {m}'
            lret = lret + f"<tr><td>{m}</td></tr>"
            sql = f"update tblalertlog set email='Y' where id={id}"
            pConf.exeSQLCon(sql,con)
        if p =='':
            SU.sendPushBullet(m)
            m = f'push alert sent {s} {m}'
            lret = lret + f"<tr><td>{m}</td></tr>"
            sql = f"update tblalertlog set push='Y' where id={id}"
            pConf.exeSQLCon(sql,con)
        print(id,m)
    time_now = datetime.today().strftime("%H %M %S")
    m=(f"End Processing Alert... {time_now}")
    lret = lret + f"<tr><td>{m}</td></tr>"
    lret = lret + "</table>"

    #send table


    cols=['sym','alertkey','catg','dt','tm','mesg','email','push']

    #sql = "select * from tblalertlog dt='2021-11-12' order by dt desc, tm desc"
    sql = f"select * from  tblalertlog where dt='{dt}' order by id desc"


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
    return tbl

def genProcAlerts():
    genOMAlert()
    genRSI80Alert()
    tbl=processAlert()
    return tbl
if __name__=="__main__":
    genOMAlert()
    #print(t)
    #genRSI80Alert()
    #t=processAlert()
    #t=genProcAlerts()
    #print(t)