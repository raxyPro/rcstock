import os
if (os.name=="nt"):
    p="C:\\Users\Rampal\\Dropbox\\AppDev\\Projects\\rcpro.in\\Jobs"
else:
    p="//home//rcprhkdi//rcpro.in//jobs//"
import sys
sys.path.insert(0, p)
import pystock_conf as pConf
import mainpage as mp

class StockMaster:
    html=""
    def getHtml(self,req):
        tbl = self.getStockMaster()
        html = f"<html><head><title>Stock Master</title></head><body>{tbl}</body></html>"
        return html
    def getData(self,req):
        if req.method == "POST":        
            act = req.form['act']
            print("enter post")        
        line = {}
        line["title"] = "Stock Master"
        line["header"] = "rax Stock Management System"
        rec = self.getStockMaster()
        return line,rec
    def getStockMaster(self):
        sql= '''
        SELECT * from tblstockmaster
            '''
        #print(sql)
        h1="id,IC Code,nse Code,stock Name"
        h1list = list(h1.split(",")) 
        d1="id,icCode,nseCode,stName"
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
        tdt.trbegin()
        for h in h1list:
            tdt.addtd(h,"")
        tdt.trend()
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
        return (tdt.tstr)


