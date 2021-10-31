#update trade-position and watch list
import config_rc1 as conf

import os
import requests
from bs4 import BeautifulSoup
import mysql.connector
import datetime
import upd_pfdata as UPD
import pystock_conf as pConf

from kiteconnect import KiteConnect
import pandas as pd
import pandas as pd
import time


def readAccessCode():
    f = open(conf.access_code, "r")
    k = f.read()
    ka = k.split("_")
    k = ka[1]
    f.close
    return k


def setKite():
    api_key = "ntjirikhzleu7v2u"
    api_secret = "j7qxsxv8hd5p9zerqfpagivztmvazcxh"
    kite = KiteConnect(api_key=api_key)
    access_token = readAccessCode()
    # access_token="7X1Q3l0fuC7FPhrOD1yqdp82mvug4sUC"
    # print(access_token)
    kite.set_access_token(access_token)
    return kite


def getQuoteTrade(seg):
    sql = f"SELECT id,nsecode,zd_cont from tbltradepos where status='Open' and catg='{seg}'"
    # print(sql)
    res, data1 = pConf.getData(sql)

    symlist = []
    slist = []
    idlist = []
    kite = setKite()
    for r in data1:
        i1 = r['id']
        nc = r['nsecode']
        ns = r['zd_cont']
        # print(ns)
        symlist.append(ns)
        idlist.append(i1)

    # print(symlist)
    # exit(1)
    # print(idlist)
    quotes = kite.quote(symlist)
    # print (quotes)
    # for q in quotes:
    # print(q)
    for ns in symlist:
        if ns in quotes:
            d = quotes[ns]
            dt = d['last_trade_time']
            ltp = d['last_price']
            # ltp=d['ohlc']['close']
            # print(s,dt,ltp)
            q = f"update tbltradepos set cprice={ltp},cdate='{dt}' where zd_cont='{ns}' and status='Open'"
            pConf.exeSQL(q)
            q = f"update tbltradepos set pl = qty * (cprice-bprice) where zd_cont='{ns}' and status='Open'"
            pConf.exeSQL(q)

            # print("Update Successfull",ns)
        else:
            print("Data Not Found for ", ns)



def getQuoteTrade_method2(seg):
    sql = f"SELECT id,nsecode,zd_cont from tbltradepos where status='Open' and catg='{seg}'"
    # print(sql)
    res, data1 = pConf.getData(sql)

    symlist = []
    slist = []
    idlist = []
    kite = setKite()
    for r in data1:
        i1 = r['id']
        nc = r['nsecode']
        ns = r['zd_cont']
        # print(ns)
        symlist.append(ns)
        idlist.append(i1)

    # print(symlist)
    # exit(1)
    # print(idlist)
    quotes = kite.quote(symlist)
    # print (quotes)
    # for q in quotes:
    # print(q)
    for ns in symlist:
        if ns in quotes:
            d = quotes[ns]
            dt = d['last_trade_time']
            ltp = d['last_price']
            # ltp=d['ohlc']['close']
            # print(s,dt,ltp)
            q = f"update tbltradepos set cprice={ltp},cdate='{dt}' where zd_cont='{ns}' and status='Open'"
            pConf.exeSQL(q)
            q = f"update tbltradepos set pl = qty * (cprice-bprice) where zd_cont='{ns}' and status='Open'"
            pConf.exeSQL(q)

            # print("Update Successfull",ns)
        else:
            print("Data Not Found for ", ns)


def listOpenPos(st, oc):
    conn = pConf.GetSQCon("local")
    if oc == "Option":
        sql = f"select id,tradekey,sno,zd_cont,pos,qty,bprice,cprice,status,datestart,catg,cdate,pl, ac,recby from tbltradepos where  status='{st}' and (catg='{oc}' or catg='Today') order by tradekey,sno"
    else:
        sql = f"select id,tradekey,sno,zd_cont,pos,qty,bprice,cprice,status,datestart,catg,cdate, pl, ac,recby from tbltradepos where  status='{st}' and (catg='{oc}' or catg='Today') order by datestart desc"
        # sql=f"select id,tradekey,sno,zd_cont,pos,qty,bprice,cprice,status,datestart,catg,cdate,0 as pl, ac from tbltradepos where  status='{st}' and (catg='{oc}' or catg='Today') order by datestart,tradekey,sno"
    # print(sql)
    # exit(1)
    df = pd.read_sql_query(sql, conn)
    df["cdate"] = df["cdate"].dt.strftime("%H:%M")
    return df

if __name__=="__main__":
    getQuoteTrade_method2('Option')
    df=listOpenPos('Open','Option')
    df