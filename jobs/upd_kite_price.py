import config_rc as conf

import os
import requests
from bs4 import BeautifulSoup
import mysql.connector
import datetime
import upd_pfdata as UPD
import pystock_conf as pConf

from kiteconnect import KiteConnect

def readKey():

    f=open(conf.request_token,"r")
    k=f.read()
    ka=k.split("_")
    k=ka[1]
    f.close
    return k



def setKite():

    api_key = "ntjirikhzleu7v2u"
    api_secret = "j7qxsxv8hd5p9zerqfpagivztmvazcxh"
    kite=KiteConnect(api_key=api_key)
    access_token = readKey()
    #access_token="B8NDDIREhJ8W6cDkt7m8jGpTC2B6B1iG"
    #print(access_token)
    kite.set_access_token(access_token)
    return kite

def getQuote(sym,kite):
    return dic_quote

def updateData(ns,q_dict):
    mydb = pConf.getMSCon()
    con = mydb.cursor()  
    sql = "select count(*) from stockdata where nsecode='" + ns + "'"
    con.execute(sql)
    res1 = con.fetchall()
    r1 =res1[0][0]
    if r1 == 0:
        sql = f"insert into stockdata(nsecode) values('{ns}') "  
        con.execute(sql)
        mydb.commit()
        print(ns + " Inserted")

    sql = "select id,nsecode from stockdata where nsecode='" + ns + "'"
    con.execute(sql)
    res1 = con.fetchall()
    id1 = res1[0][0]

    n = q_dict["Name"]
    d = q_dict["pDate"]
    o = q_dict["Open"]
    h = q_dict["High"]
    l = q_dict["Low"]
    c = q_dict["Close"]
    pp = q_dict["Pclose"]
    h52= q_dict["52-wk high"]
    print(d)
    #l52= q_dict["52-wk low"]
    #qstr= q_dict["ResponseStr"]

    l52= 0
    qstr= ''

    #print(q_dict)  
    sql = f"update stockdata set nsecode='{ns}',nse_name='{n}',data_dt='{d}',o_p={o},o_h={h},o_l={l}, "
    sql = sql + f" o_c={c},o_prev={pp},h52={h52},l52={l52},googStr='{qstr}' where id={id1}"
    #print(sql)
    try:
      con.execute(sql)
      mydb.commit()
      print(ns + " Updated")  
    except:
      print("error....................")
      print(sql)        

def getQuote(stlist):
    mydb = pConf.getMSCon()
    con = mydb.cursor()
    if stlist == "PF":
        sql = f"""SELECT p.id as PID,p.iccode,s.nsecode,s.stName , p.bprice, p.qty from tblportfolio p
        LEFT Join tblstockmaster s ON p.iccode = s.iccode
        """
    if stlist == "FO":
        sql = "SELECT id,iccode,nseCode,lot from tblstockmaster where fostock='Y'"    
    if stlist == "TB":
        sql = "SELECT distinct tb.id,ic_code,s.nsecode from tbltradebook tb Join tblstockmaster s ON tb.ic_code = s.iccode"
    con.execute(sql)
    res = con.fetchall()
    symlist=[]
    for r in res:  
      ns=r[2]
      symlist.append("NSE:"+ns)
    #print(symlist)
    kite = setKite()
    quotes=kite.quote(symlist)
    
    #print(quotes)
    #for x in quotes:
    #    print(x)

    for s in symlist:
        if s in quotes:
            d=quotes[s]

            dt=d['timestamp']
            dtstr=f"{dt.year}-{dt.month}-{dt.day} {dt.hour}:{dt.minute}"
            #print(dtstr)
            q_dict={}
            q_dict["pDate"]= dtstr
            q_dict["Name"]=s.split(":")[1]
            q_dict["Open"]=d['ohlc']['open']
            q_dict["High"]=d['ohlc']['high']
            q_dict["Low"]=d['ohlc']['low']
            q_dict["Close"]=d['last_price']
            q_dict["Pclose"]=d['last_price']
            q_dict["52-wk high"]=0
            ns=s.split(":")[1]
            print(ns,q_dict["Pclose"])
            #if ns=="RBLBANK":
            #    print(d)
            updateData(ns,q_dict)  
            #print(q_dict)
    
    #print(quotes)
    #q_dict=getQuote("NSE: "+ns)
    #updateData(ns,q_dict)  

    UPD.updateportfolio()


def getQuoteTrade():
    sql = "SELECT nsecode,zd_cont from tbltradepos"
    res,data1 = pConf.getData(sql)
    print(res)

    symlist=[]
    for r in data1:
      ns=r['zd_cont']
      symlist.append("NFO:"+ns)
    #print (symlist)
    kite = setKite()
    quotes=kite.quote(symlist)
    #print (quotes)
    #for q in quotes:
    #    print(q)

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

if __name__ == "__main__":
    #getQuote("PF")
    #getQuote("FO")
    #getQuote("TB")
    getQuoteTrade() #Trade Position
       

      
    
