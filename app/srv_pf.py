import os
import mainpage as mp
if (os.name=="nt"):
    p="C:\\Users\Rampal\\Dropbox\\AppDev\\Projects\\rcpro.in\\Jobs"
else:
    p="//home//rcprhkdi//rcpro.in//jobs//"
import sys
sys.path.insert(0, p)


import decimal
sys.path.insert(0, p)
import pystock_conf as pConf
import json


#import bson
#from bson import json_util

#{'id': 13, 'status': 'O', 'ac': 'Nilesh', 'icCode': 'CORINT', 'stName': 'Coromandel International\r\n', 'sDate': datetime.date(2020, 6, 17), 'Qty': 37, 'bPrice': Decimal('686.85'), 'uDate': datetime.datetime(2020, 6, 23, 14, 26), 'visualDate': '2020-06-23 14:26:00', 'uPrice': Decimal('723.10'), 'pl': 1341.25, 'plp': 5.28, 'qSettle': 0, 'sPrice': Decimal('0.00'), 'BuyOrderRef': '20200617N900027177', 'SellOrderRef': '', 'remark': 0, 'invAmt': Decimal('25413.45'), 'valAmt': Decimal('26754.70'), 'nseCode': 'COROMANDEL'}

def ffd(d):
    return d.strftime('%d-%b-%y')

def ffdt(d):
    return d.strftime('%d-%b-%y %H:%M')

def ff(v):
    try:
        return "{:,.2f}".format(v)
    except:
        return v
    

def getPortfolioClosed():
    ac = "Nilesh"

    sql= "SELECT p.*,s.*,sd.* FROM tblportfolio p LEFT Join tblstockmaster s ON p.iccode = s.iccode "
    sql= sql + f" left join stockdata sd on s.nseCode = sd.nseCode where ac='{ac}' and qsettle<>0"
    t = "Portoflio - Closed Portfolio Details"
    h1="Stock Name,	Start Date,	Qty,Buy Price,Sell Qty,Sell Price,PL,TAX,NET-PL,PLP,CMP Date,CMP,Info"
    h1list = list(h1.split(",")) 
    d1="StockName,StartDate,Qty,BuyPrice,SellQty,SellPrice,PL,TAX,NETPL,PLP,CMPDate,CMP,Info"
    d1list = list(d1.split(",")) 

    mydb = pConf.getMSCon()
    con = mydb.cursor(dictionary=True) 
    con.execute(sql)
    res = con.fetchall()
    ret_list = []
    tot_pl = 0
    for r in res:
        ret_dict = {}
        info = ""
        q = r["Qty"]
        p = r["bPrice"]
        sp = r["sPrice"]
        iamt = q * p
        vamt = q * sp
        pl = vamt -iamt
        if pl>0:
            tax = pl * decimal.Decimal(0.1794)
        else:
            tax = 0
        tax = round(tax,2)
        netpl = pl-tax
        plp = ((vamt -iamt)/iamt) * 100
        plpd = f"{round(plp,2)} %"
        if plp >= 10:
            info = "Target Met"
        if plp>5 and plp<10:
            info = "Partial Target Met"
        #tot_inv=tot_inv+
        #tot_val=tot_val+
        tot_pl=tot_pl + pl
        #tot_plp = tot_plp+
        sdf=ffd(r["sDate"])
        udf=ffdt(r["uDate"])
        ret_dict["StockName"] = r["stName"]
        ret_dict["StartDate"] = sdf
        ret_dict["Qty"] = q
        ret_dict["BuyPrice"] = p
        ret_dict["SellQty"] = r["qSettle"]
        ret_dict["SellPrice"] = r["sPrice"]
        ret_dict["TAX"] = tax
        ret_dict["NETPL"] = netpl
        ret_dict["PL"] = pl
        ret_dict["PLP"] = plpd
        ret_dict["CMP"] = r["uPrice"]
        ret_dict["CMPDate"] = udf
        ret_dict["Info"] = info
        ret_list.append(ret_dict)
        #print(r)    
    return (ret_list,h1list,d1list,t)

def getPortfolio(m):
    print("pfview " + m)
    ac = "Nilesh"

    sql= f"SELECT p.*,s.*,sd.* FROM tblportfolio p LEFT Join tblstockmaster s ON p.iccode = s.iccode left join stockdata sd on s.nseCode = sd.nseCode where ac='{ac}' and qsettle=0"
    if m=="Full":
        t = "Portoflio - Quick Full Details"
        h1 = "Stock Name,Start Date,Qty,Buy Price,CMP Date,CMP,Inv Amt,Value Now,PL,PLP,Info"
        h1list = list(h1.split(",")) 
        d1 = "StockName,StartDate,Qty,BuyPrice,CMPDate,CMP,InvAmt,ValueNow,PL,PLP,Info"
        d1list = list(d1.split(",")) 


    if m=="Quick":
        t = "Portoflio - Quick OverView"
        h1 = "Stock Name,Qty,Buy Price,CMP Date,CMP,PL,PLP,Info"
        h1list = list(h1.split(",")) 
        d1 = "StockName,Qty,BuyPrice,CMPDate,CMP,PL,PLP,Info"
        d1list = list(d1.split(",")) 

    if m=="Price":
        t = "Portoflio - Price Details"
        h1 = "Stock Name,Qty,Buy Price,CMP Date,CMP,PL,PLP,Open,High,Low,Close"
        h1list = list(h1.split(",")) 
        d1 = "StockName,Qty,BuyPrice,CMPDate,CMP,PL,PLP,Open,High,Low,Close"
        d1list = list(d1.split(",")) 

    mydb = pConf.getMSCon()
    con = mydb.cursor(dictionary=True) 
    con.execute(sql)
    res = con.fetchall()
    ret_list = []
    tot_inv = 0
    tot_val = 0 
    tot_pl = 0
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
        
        if plp >= 10:
            info = "UP(10%+)- Consider Booking Profit"
        if plp>5 and plp<10:
            info = "UP(5%+)- Doing Well"

        tot_inv=tot_inv+iamt
        tot_val=tot_val+vamt
        tot_pl=tot_pl + pl
        #tot_plp = tot_plp+


        ret_dict["StockName"] = r["stName"]
        ret_dict["StartDate"] = ffd(r["sDate"])
        ret_dict["Qty"] = q
        ret_dict["BuyPrice"] = p
        ret_dict["CMP"] = up
        ret_dict["CMPDate"] = ffdt(r["uDate"])
        ret_dict["InvAmt"] = ff(iamt)
        ret_dict["ValueNow"] = ff(vamt)
        ret_dict["PL"] = ff(pl)
        ret_dict["PLP"] = ff(plp) + "%"
        ret_dict["Info"] = info
        ret_dict["Open"] = ff(r["o_p"])
        ret_dict["High"] = ff(r["o_h"])
        ret_dict["Low"] = ff(r["o_l"])
        ret_dict["Close"] = ff(r["o_c"])
        ret_list.append(ret_dict)
    #print(r)
    ret_dict = {}
    ret_dict["StockName"] = "Total"
    ret_dict["InvAmt"] = ff(tot_inv)
    ret_dict["ValueNow"] = ff(tot_val)
    ret_dict["PL"] = ff(tot_pl)
    plp = ((tot_val -tot_inv)/tot_inv) * 100
    plpd=ff(plp)
    ret_dict["PLP"] = plpd + "%"
    ret_list.append(ret_dict)
    return (ret_list,h1list,d1list,t)
    


def getTradeBook():

    ac = "Nilesh"
    sql= '''
    SELECT t.id,ic_code,stName,tdt,tqty,bprice,ac,remark,data_dt,o_c,oref,brk FROM tbltradebook t
    LEFT Join tblstockmaster s ON t.ic_code = s.iccode
    left join stockdata sd on s.nseCode = sd.nseCode order by oref desc
        '''
    #print(sql)
    h1="id,IC Code,Stock Name,Date,Qty,Price,ac,remark,CMP Date,CMP,Order,Brk"
    h1list = list(h1.split(",")) 
    d1="id,ic_code,stName,tdt,tqty,bprice,ac,remark,data_dt,o_c,oref,brk"
    d1list = list(d1.split(",")) 
    #for cn in d1list:
    #    print(cn)

    tdt = mp.dataTable() 
    mydb = pConf.getMSCon()
    con = mydb.cursor(dictionary=True) 
    con.execute(sql)
    res = con.fetchall()
    ret_list = []
    #print(res)
    for r in res:
        ret_dict = {}
        tdt.trbegin()
        for cn in d1list:
            #print(cn)
            ret_dict[cn] = r[cn]
            tdt.addtd(r[cn],"")
        tdt.trend()
        ret_list.append(ret_dict)
    tdt.close()
    #print(tdt.tstr)
    #return (ret_list,h1list,d1list)
    return (tdt.tstr)

if __name__ == "__main__":
    #(res,h,d) = getTradeBook()
    t = getTradeBook()
    print(t)
    #print(res)
if __name__ == "__main1__":
    (res,h,d,t)=getPortfolio('Full')
    print(h)
    print(d)
    (res,h,d,t)=getPortfolioClosed()
    print(res)
    #print(res)
    #print(res)
