#25-Aug-21 this is service program called from RaxStockJobs5Min

import config_rc as conf
import ServiceStockQuote as SSQ
import ServiceNseTools as SNT
import os
import requests
from bs4 import BeautifulSoup
import mysql.connector
from datetime import datetime
import upd_pfdata as UPD
import pystock_conf as pConf



def CalcSMA(ncode):
    sql = f"SELECT * from tbl5min where nsecode='{ncode}' and dateclose>'2021-04-20' order by dateclose "
    #print(sql)
    res,data1 = pConf.getData(sql)
    #print(data1)
    s20=[]
    s50=[]
    s=[]
    i = 0
    for r in data1:
        i = i +1
        id=r['id']
        ns=r['nsecode']
        dt=r['dateclose']
        cp=r['cprice']
        #print(ns,dt,cp)
        s50.append(cp)
        s20.append(cp)
        if i>=20:
            a=sum(s20)/20
            #print("Average 20", a)
            s20.pop(0)
            sql = f"update tbl5min set sma20={a} where id={id}"
            s.append(sql)
        if i>=50:
            a=sum(s50)/50
            #print("Average 50", sum(s50)/50)
            s50.pop(0)
            sql = f"update tbl5min set sma50={a} where id={id}"
            s.append(sql)

    for s1 in s:
        pConf.exeSQL(s1)
        #print(s1, " Executed Successfully")
    print("SMA Calculated Successfully for",ncode)


def get5MinData():
    symlist=['NSE:NIFTY 50','NSE:NIFTY BANK','NSE:RELIANCE']
    #symlist = ['NSE:NIFTY 50']

    #for q in quotes:
    #    print(q)
    #exit(1)
    quotes = SSQ.getKiteQuote(symlist)
    print(quotes)
    for s in symlist:
        if s in quotes:
            d=quotes[s]
            dt=d['timestamp']
            ltp=d['last_price']
            #print(s,dt,ltp)
            s1 = s.replace("NSE:","")
            q = f"insert into tbl5min (nsecode,dateclose,cprice) values('{s1}','{dt}',{ltp}) "
            print(q)
            pConf.exeSQL(q)
            print("Update Successfull",s1)
        else:
            print("Data Not Found for ",s)

def getTradePosQuote(qs):
    if qs == "nsetools":
        sql = "SELECT id,nsecode,zd_cont,cfo,expdt,stk,typ from tbltradepos where status='Open'"
        #sql = "SELECT id,nsecode,zd_cont,cfo,expdt,stk,typ from tbltradepos where cfo='O' and status='Open'"
        res, data1 = pConf.getData(sql)
        for r in data1:
            i1 = r['id']
            nc = r['nsecode']
            exp= r['expdt']
            ns = r['zd_cont']
            cfo = r['cfo']
            stk = r['stk']
            typ = r['typ']
            if cfo == 'C':
                ltp, dt = SNT.getLastQuoteCash(nc)
            if cfo == 'F':
                ltp, dt = SNT.getLastQuoteFO('F',nc,exp)
            if cfo == 'O':
                ltp, dt = SNT.getLastQuoteFO('O',nc,exp,stk,typ)

            q = f"update tbltradepos set cprice={ltp},cdate='{dt}' where zd_cont='{ns}' and status='Open'"
            print(q)
            pConf.exeSQL(q)
            q = f"update tbltradepos set pl = qty * (cprice-bprice) where zd_cont='{ns}' and status='Open'"
            pConf.exeSQL(q)


    if qs == "kite":
        sql = "SELECT nsecode,zd_cont from tbltradepos where status='Open'"
        res,data1 = pConf.getData(sql)
        symlist=[]
        for r in data1:
          ns=r['zd_cont']
          symlist.append(ns)
        print (symlist)
        quotes=SSQ.getKiteQuote(symlist)

        for s in symlist:
            if s in quotes:
                d=quotes[s]
                dt=d['last_trade_time']
                ltp=d['last_price']
                #print(s,dt,ltp)
                s1 = s.replace("NFO:","")
                q = f"update tbltradepos set cprice={ltp},cdate='{dt}' where zd_cont='{s1}'"
                pConf.exeSQL(q)
                print("Update Successfull",s1)
            else:
                print("Data Not Found for ",s)

def generateAlert():
    # s1 = "update tblalertmaster set status='', statusremk=''"
    # pConf.exeSQL(s1)

    sql = "SELECT sym,sup,res,ath,status,statusremk from tblalertmaster "
    res,data1 = pConf.getData(sql)
    print(res)

    in_d={}
    symlist=[]
    for r in data1:
        d1 = {}
        ns=r['sym']
        symlist.append(ns)
        d1['sup'] = r['sup']
        d1['res'] = r['res']
        d1['ath']=r['ath']
        d1['status'] = r['status']
        d1['statusremk'] = r['statusremk']
        in_d[ns]=d1

    quotes = SSQ.getLtpYahoo(symlist)
    log1=pConf.getLogger("upd_5_min","Jobs5Min.log")
    log1.info(f"Quotes = {quotes}" )

    # quotes= {'Reliance': {'last_trade_time': '2021-8-27 15:29', 'last_price': 2227.39990234375}, 'BhartiArtl': {'last_trade_time': '2021-8-27 15:29', 'last_price': 588.4500122070312}, 'LT': {'last_trade_time': '2021-8-27 15:29', 'last_price': 1638.0999755859375}, 'AsianPaint': {'last_trade_time': '2021-8-27 15:29', 'last_price': 3036.800048828125}, 'AdaniPorts': {'last_trade_time': '2021-8-27 15:29', 'last_price': 726.0}, 'HDFC': {'last_trade_time': '2021-8-27 15:29', 'last_price': 2718.199951171875}, 'ICICIBANK': {'last_trade_time': '2021-8-27 15:29', 'last_price': 699.4500122070312}, 'SBIN': {'last_trade_time': '2021-8-27 15:29', 'last_price': 411.5}, 'KotakBank': {'last_trade_time': '2021-8-27 15:29', 'last_price': 1713.550048828125}, 'AxisBank': {'last_trade_time': '2021-8-27 15:29', 'last_price': 752.4000244140625}, 'Indusindbk': {'last_trade_time': '2021-8-27 15:29', 'last_price': 990.7000122070312}, 'INFY': {'last_trade_time': '2021-8-27 15:29', 'last_price': 1707.0}, 'TCS': {'last_trade_time': '2021-8-27 15:29', 'last_price': 3717.0}, 'TECHM': {'last_trade_time': '2021-8-27 15:29', 'last_price': 1440.800048828125}, 'WIPRO': {'last_trade_time': '2021-8-27 15:29', 'last_price': 634.9500122070312}, 'HCLTECH': {'last_trade_time': '2021-8-27 15:29', 'last_price': 1162.0}, 'MPHASIS': {'last_trade_time': '2021-8-27 15:29', 'last_price': 2887.050048828125}, 'LTI': {'last_trade_time': '2021-8-27 15:29', 'last_price': 5233.60009765625}, 'MINDTREE': {'last_trade_time': '2021-8-27 15:29', 'last_price': 3643.050048828125}, 'COFORGE': {'last_trade_time': '2021-8-27 15:29', 'last_price': 5077.0}, 'OFSS': {'last_trade_time': '2021-8-27 15:29', 'last_price': 4775.0}, 'NAUKRI': {'last_trade_time': '2021-8-27 15:29', 'last_price': 5895.64990234375}, 'Bajaj-Auto': {'last_trade_time': '2021-8-27 15:29', 'last_price': 3699.449951171875}, 'M&M': {'last_trade_time': '2021-8-27 15:29', 'last_price': 775.1500244140625}, 'TataMotors': {'last_trade_time': '2021-8-27 15:29', 'last_price': 285.70001220703125}, 'HeroMotoCo': {'last_trade_time': '2021-8-27 15:29', 'last_price': 2674.050048828125}, 'Maruti': {'last_trade_time': '2021-8-27 15:29', 'last_price': 6624.85009765625}, 'EicherMot': {'last_trade_time': '2021-8-27 15:29', 'last_price': 2576.10009765625}, 'Hindalco': {'last_trade_time': '2021-8-27 15:29', 'last_price': 438.25}, 'UPL': {'last_trade_time': '2021-8-27 15:29', 'last_price': 727.0499877929688}, 'JSWSteel': {'last_trade_time': '2021-8-27 15:29', 'last_price': 677.4500122070312}, 'TataSteel': {'last_trade_time': '2021-8-27 15:29', 'last_price': 1382.0999755859375}, 'SunPharma': {'last_trade_time': '2021-8-27 15:29', 'last_price': 771.4000244140625}, 'DivisLab': {'last_trade_time': '2021-8-27 15:29', 'last_price': 4910.5498046875}, 'Drreddy': {'last_trade_time': '2021-8-27 15:29', 'last_price': 4592.5}, 'Cipla': {'last_trade_time': '2021-8-27 15:29', 'last_price': 923.9000244140625}, 'ITC': {'last_trade_time': '2021-8-27 15:29', 'last_price': 205.89999389648438}, 'NESTLEIND': {'last_trade_time': '2021-8-27 15:29', 'last_price': 19957.349609375}, 'HINDUNILVR': {'last_trade_time': '2021-8-27 15:29', 'last_price': 2677.949951171875}, 'GRASIM': {'last_trade_time': '2021-8-27 15:29', 'last_price': 1458.300048828125}, 'BRITANNIA': {'last_trade_time': '2021-8-27 15:29', 'last_price': 3935.0}}

    #print (symlist)
    #kite = setKite()
    #quotes=kite.quote(symlist)
    #print (quotes)
    #print(type(quotes[0]))
    #for q in quotes:
    #    print(q)
    #    pass
    #exit(1)
    #for q in quotes:
    #    print(q)
    today_date = datetime.today()
    t_d = datetime.strftime(today_date, "%Y-%m-%d")
    t_d_1 = datetime.strftime(today_date, "%Y-%m-%d %H:%m")
    for s in symlist:
        if s in quotes:
            d=quotes[s]
            dt=d['last_trade_time']
            ltp=d['last_price']
            sup = in_d[s]['sup']
            res = in_d[s]['res']
            ath = in_d[s]['ath']
            status = in_d[s]['status'].strip()
            statusremk = str(in_d[s]['statusremk']).strip()
            if (sup !=0) and ltp <= sup and "S" not in status:
                new_s = status+"S"
                new_s_r=statusremk+f'Support Triggered at {t_d} '

                alert_str=f"Support level {sup} Breached for {s}, price now is {ltp} Time:{t_d_1}"
                print(alert_str)
                if SSQ.sendAlert(email_notify=True,mobile_notify=True,msg=alert_str) == True:
                    q = f"update tblalertmaster set status='{new_s}', statusremk='{new_s_r}' where sym='{s}'"
                    pConf.exeSQL(q)
                    print("Support Update Successfull", s)
                    status = new_s
                    statusremk = new_s_r
            if (res!=0) and ltp >= res and "R" not in status:
                new_s = status+"R"
                new_s_r=statusremk+f'Resistance Triggered at {t_d} '
                #print(new_s_r)
                alert_str = f"Resistence level {res} Breached for {s}, price now is {ltp} Time:{t_d_1}"
                print(alert_str)
                if SSQ.sendAlert(email_notify=True, mobile_notify=True, msg=alert_str) == True:
                    q = f"update tblalertmaster set status='{new_s}', statusremk='{new_s_r}' where sym='{s}'"
                    pConf.exeSQL(q)
                    print("Resistance Update Successfull", s)
                    status = new_s
                    statusremk = new_s_r
            if ath != 0 and ltp >= ath and "M" not in status:
                if ath != res:
                    new_s = status+"M"
                    new_s_r =statusremk+f'MAX Triggered at {t_d} '

                    alert_str = f"Max level {ath} Breached for {s}, price now is {ltp} Time:{t_d_1}"
                    print(alert_str)
                    if SSQ.sendAlert(email_not=True, mobile_not=True, msg=alert_str) == True:
                        q = f"update tblalertmaster set status='{new_s}', statusremk='{new_s_r}' where sym='{s}'"
                        pConf.exeSQL(q)
                        print("Maximum Update Successfull", s)
                        status = new_s
                        statusremk = new_s_r

            print(s,dt,ltp)
            q = f"update tblalertmaster set cmpnow={ltp},cmpdt='{dt}' where sym='{s}'"
            pConf.exeSQL(q)
            #print("CMP Update Successfull for",s)
        else:
            print("Quote Data Not Found For  ",s)

if __name__ == "__main__":

    getTradePosQuote("nsetools") #Trade Position
    #get5MinData()
    #CalcSMA('NIFTY 50')
    #CalcSMA('NIFTY BANK')
    #CalcSMA('RELIANCE')
    #generateAlert()

      
    
