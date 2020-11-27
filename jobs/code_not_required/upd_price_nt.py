#update price from nsetools
import config_rc as conf

import os
import requests

import mysql.connector
from datetime import datetime
import upd_pfdata as UPD
import pystock_conf as PYC
from nsetools import Nse

def getQuote(sym,kite):
    return dic_quote

def updateData(ns,q_dict):


    sql = "select count(*) from stockdata where nsecode='" + ns + "'"
    res,ds=PYC.getData(sql)
    if ds == False:
        sql = f"insert into stockdata(nsecode) values('{ns}') "  
        PYC.exeSQL(sql)
        print(ns + " Inserted")
    #get the ID for the Update
    sql = "select id,nsecode from stockdata where nsecode='" + ns + "'"
    res,ds=PYC.getData(sql)
    id1 = ds[0]['id']

    n = q_dict["Name"]
    d = q_dict["pDate"]
    o = q_dict["Open"]
    h = q_dict["High"]
    l = q_dict["Low"]
    c = q_dict["Close"]
    pp = q_dict["Pclose"]
    h52= q_dict["52-wk high"]
    l52= q_dict["52-wk low"]
    #print(d)
    
    #qstr= q_dict["ResponseStr"]

    qstr= ''

    #print(q_dict)  
    sql = f"update stockdata set nsecode='{ns}',nse_name='{n}',data_dt='{d}',o_p={o},o_h={h},o_l={l}, "
    sql = sql + f" o_c={c},o_prev={pp},h52={h52},l52={l52},googStr='{qstr}' where id={id1}"
    #print(sql)
    #exit(1)
    try:
      PYC.exeSQL(sql)
      print(ns + " Updated")  
    except:
      print("error....................")
      print(sql)        

def getQuote(stlist):
    sql=""
    if stlist == "PF":
        sql = f"""SELECT p.id as PID,p.iccode,s.nsecode,s.stName , p.bprice, p.qty from tblportfolio p
        LEFT Join tblstockmaster s ON p.iccode = s.iccode
        """
    if stlist == "FO":
        sql = "SELECT id,iccode,nsecode,lot from tblstockmaster where fostock='Y'"    
    if stlist == "TB":
        sql = "SELECT distinct tb.id,ic_code,s.nsecode from tbltradebook tb Join tblstockmaster s ON tb.ic_code = s.iccode"
    res,ds=PYC.getData(sql)
    symlist=[]
    oNse = Nse()
    for r in ds:  
        #print(r)
        ns=r['nsecode']
        #print(ns)
        try:
            q = oNse.get_quote(ns)
            q_dict={}
            dt=q['secDate']
            dt1=dt.split(" ")[0]
            tm1=dt.split(" ")[1]
            if tm1=="00:00:00":
                tm1="15:30:00"
            dt=datetime.strptime(dt1+ " "+tm1,"%d-%b-%Y %H:%M:%S")
            dtstr=f"{dt.year}-{dt.month}-{dt.day} {dt.hour}:{dt.minute}"
            #print(q)
            #exit(1)
            q_dict["pDate"]=dtstr
            q_dict["Name"]=q['companyName'].replace("'","~")
            q_dict["Open"]=q['open']
            q_dict["Low"]=q['dayLow']
            q_dict["High"]=q['dayHigh']
            q_dict["Close"]=q['lastPrice']
            q_dict["Pclose"]=q['lastPrice']
            q_dict["52-wk high"]=q['high52']
            q_dict["52-wk low"]=q['low52']
            #print(q_dict)
            updateData(ns,q_dict)
            #print("Success for ",ns)
        except:
            print("Failed for ",ns)
            exit(1)
        #exit(1)
if __name__ == "__main__":
    getQuote("PF")
    getQuote("FO")
    getQuote("TB")
    UPD.updateportfolio()
       


