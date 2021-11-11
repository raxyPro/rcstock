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


def CheckOMAlert():
    f = r'C:\Users\Rampal\Dropbox\AppDev\Projects\rcpro.in\app\Option_Multiplier_DashBoard.xls'
    df = pd.read_excel(f, index_col=0, sheet_name='TodayTrade')
    #get the Open Positions
    f1 = r'C:\Users\Rampal\Dropbox\InvestingTrading\OpenPos.xls'
    df1 = pd.read_excel(f1, index_col=0, sheet_name='TradePos')

    df1 = df1[(df1.Rec =='OM') & (df1.Status != 'Close')]
    df1['cont'] = df1['SYMBOL']  + df1['Expiry']+df1['Contract']
    df1['cont'] = 'NFO:' + df1['cont'].apply(lambda x: x.replace("E-",""))
    #print(df1['cont'])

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
        if ltp_h >= e:
            #r = "Entry Triggered"
            dct_alert[cont+'Entry'] = f'Entry Triggered for {cont} at {time_now} entry {e} ltp {ltp_h}'
        if ltp_h >= t:
            dct_alert[cont+'Target'] = f'Target Triggered for {cont} at {time_now} entry {e} ltp {ltp_h}'
        if ltp_l <= s:
            #print("SL " , cont)
            cond=f'cont == "{cont}" '
            #print(cond)
            df2 = df1.query(cond)
            if len(df2)>0:
                x = df2.iloc[0].cont
                #print(type(x))
                dct_alert[cont + 'SL'] = f'SL Triggered for {cont} at {time_now} entry {e} ltp {ltp_l}'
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
        print(dct_alert[d])

if __name__=="__main__":
    CheckOMAlert()