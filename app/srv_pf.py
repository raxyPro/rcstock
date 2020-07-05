p="C:\\Users\Rampal\\Dropbox\\AppDev\\Projects\\rcpro.in\\autoJobs"
#print(p)
#service to return the portfolio data
sys.path.insert(0, p)
import pystock_conf as pConf
import json
import os
import sys
import bson
#from bson import json_util

def getPortfolio(m):
    ac = "Nilesh"
    if m=="full":
        h1 = "Stock Name,Start Date,Qty,Buy Price,CMP Date,CMP,Inv Amt,Value Now,PL,PLP,Info ";
        sql= f"SELECT p.*,s.* FROM tblportfolio p LEFT Join tblstockmaster s ON p.iccode = s.iccode where ac='{ac}' and qsettle=0"
    mydb = pConf.getMSCon()
    con = mydb.cursor(dictionary=True) 
    con.execute(sql)
    res = con.fetchall()
    return res
    

if __name__ == "__main__":
    res=getPortfolio('full')
    print(res)
    #print(res)
