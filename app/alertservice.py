import DirConfig as DC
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
import ServiceUtil as SU

def SaveAlert2DB(sym,cont,typ,sub,mesg):
    sql = ""
def CheckOMAlert():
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
    print(f"Started Processing Alert... {time_now}")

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
        # ltp = cmps[cont]['last_price']
        ltp_h = cmps[cont]['ohlc']['high']  # if high crosses means the trade was triggered during the day
        ltp_l = cmps[cont]['ohlc']['low']  # if high crosses means the trade was triggered during the day
        ltp = cmps[cont]['ohlc']['close']
        #print(cont,e,t,s,ltp_h,ltp_l)
        r = ''
        dct_alert = {}
        dct_alert['sym'] = sym
        dct_alert['alertkey'] = cont
        dct_alert['dt'] = datetime.today().strftime("%Y-%m-%b")
        dct_alert['tm'] = datetime.today().strftime("%H-%M-%S")
        if ltp_h >= e:
            #print("Entry Triggered",cont)
            sub = f'{cont} Entry Alert'
            mesg=f'Entry Triggered for {cont} at {time_now} entry {e} ltp {ltp_h}'
            dct_alert['typ'] = 'Entry Alert'
            dct_alert['mesg'] = mesg
            dct_alert['sub'] = sub
            lsta.append(dct_alert)
        if ltp_h >= t:
            #print("Target Triggered",cont)
            sub = f'{cont} Entry Alert'
            mesg=f'Target Achieved for {cont} at {time_now} entry {e} ltp {ltp_h}'
            dct_alert['typ'] = 'Target Alert'
            dct_alert['mesg'] = mesg
            dct_alert['sub'] = sub
            lsta.append(dct_alert)
        if ltp_l <= s:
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

    today_dt = dt
    lret=[]
    sql = "select * from  tblalertlog where dt='{today_dt}'"
    res,data = pConf.getDataCon(sql,con)
    #print(data)
    for d in data:
        id = d['id']
        e = d['email']
        p = d['push']
        s = d['sub']
        m = d['mesg']
        if e == '':
            SU.sendEmail(s,m)
            lret.append(f'email alert sent {s} {m}')
            sql = f"update tblalertlog set email='Y' where id={id}"
            pConf.exeSQLCon(sql,con)
        if p =="":
            SU.sendPushBullet(m)
            lret.append(f'push alert sent {s} {m}')
            sql = f"update tblalertlog set push='Y' where id={id}"
            pConf.exeSQLCon(sql,con)
        #print(id,e)
    time_now = datetime.today().strftime("%H %M %S")
    print(f"End Processing Alert... {time_now}")
    return lret
if __name__=="__main__":
    CheckOMAlert()