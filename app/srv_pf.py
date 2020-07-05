p="C:\\Users\Rampal\\Dropbox\\AppDev\\Projects\\rcpro.in\\autoJobs"
#print(p)
#service to return the portfolio data
import sys

sys.path.insert(0, p)
import pystock_conf as pConf
import json
import os
import bson
#from bson import json_util

#{'id': 13, 'status': 'O', 'ac': 'Nilesh', 'icCode': 'CORINT', 'stName': 'Coromandel International\r\n', 'sDate': datetime.date(2020, 6, 17), 'Qty': 37, 'bPrice': Decimal('686.85'), 'uDate': datetime.datetime(2020, 6, 23, 14, 26), 'visualDate': '2020-06-23 14:26:00', 'uPrice': Decimal('723.10'), 'pl': 1341.25, 'plp': 5.28, 'qSettle': 0, 'sPrice': Decimal('0.00'), 'BuyOrderRef': '20200617N900027177', 'SellOrderRef': '', 'remark': 0, 'invAmt': Decimal('25413.45'), 'valAmt': Decimal('26754.70'), 'nseCode': 'COROMANDEL'}

def getPortfolio(m):
    ac = "Nilesh"
    if m=="full":
        t = "Details Portoflio"
        h1 = "Stock Name,Start Date,Qty,Buy Price,CMP Date,CMP,Inv Amt,Value Now,PL,PLP,Info"
        h1list = list(h1.split(",")) 

        d1 = "StockName,StartDate,Qty,BuyPrice,CMPDate,CMP,InvAmt,ValueNow,PL,PLP,Info"
        d1list = list(d1.split(",")) 
        sql= f"SELECT p.*,s.* FROM tblportfolio p LEFT Join tblstockmaster s ON p.iccode = s.iccode where ac='{ac}' and qsettle=0"
    mydb = pConf.getMSCon()
    con = mydb.cursor(dictionary=True) 
    con.execute(sql)
    res = con.fetchall()
    ret_list = []
    
    for r in res:
        ret_dict = {}
        info = ""
        q = r["Qty"]
        p = r["bPrice"]
        up = r["uPrice"]
        iamt = q * p
        vamt = q * up
        pl = vamt -iamt
        plp = ((vamt -iamt)/iamt) * 100
        plp = f"{round(plp,2)} %"
        if pl>10:
            info = "Consider Booking Profit"
        ret_dict["StockName"] = r["stName"]
        ret_dict["StartDate"] = r["sDate"]
        ret_dict["Qty"] = q
        ret_dict["BuyPrice"] = p
        ret_dict["CMP"] = up
        ret_dict["CMPDate"] = r["uDate"]
        ret_dict["InvAmt"] = iamt
        ret_dict["ValueNow"] = vamt
        ret_dict["PL"] = pl
        ret_dict["PLP"] = plp
        ret_dict["Info"] = ""
        ret_list.append(ret_dict)
        #print(r)    
    return (ret_list,h1list,d1list,t)
    

if __name__ == "__main__":
    (res,h,d,t)=getPortfolio('full')
    print(h)
    print(d)
    #print(res)
    #print(res)
