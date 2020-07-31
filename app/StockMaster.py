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
        resp = {}
        resp["code"] = 00
        resp["desc"] = "Success"        
        if req.method == "POST":        
            act = req.form['act']
            print(f"enter post {act}")
            if act=="add":
                ic = req.form['txtic']
                resp = self.AddRec(req)   
            if act=="del":
                id = req.form['id']
                resp = self.DelRec(id)   

        line = {}
        line["title"] = "Stock Master"
        line["header"] = "rax Stock Management System"
        try:
            rec = self.getStockMaster()
        except:
            resp["code"] = 99
            resp["desc"] = resp["desc"] + "Error While Getting Stock Master"
        return resp,line,rec

    def AddRec(self,req):

        resp = {}
        resp["code"] = 00
        resp["desc"] = "Success"

        ic = req.form['txtic']
        nc = req.form['txtnc']
        sn = req.form['txtsn']
        mydb = pConf.getMSCon()
        con = mydb.cursor(prepared=True)         
        print(ic,nc,sn)
        sql = "INSERT INTO tblStockMaster (icCode,nseCode,stName) values (%s, %s, %s)" 
        print(sql)
        try:
            con.execute(sql,(ic,nc,sn))
            mydb.commit()
        except Exception as e:
            resp["code"] = 99
            resp["desc"] = str(e)
        return resp

    def DelRec(self,id):
        resp = {}
        resp["code"] = 00
        resp["desc"] = "Success"
        mydb = pConf.getMSCon()
        con = mydb.cursor()         
        sql = f"delete from tblStockMaster where id={id}" 
        print(sql)
        try:
            con.execute(sql)
            mydb.commit()
        except Exception as e:
            resp["code"] = 99
            resp["desc"] = str(e)
        return resp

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
        tdt.th_begin()
        for h in h1list:
            tdt.addtd(h,"")
        tdt.addtd("Action","")            # add additional column
        tdt.th_end()
        for r in res:
            ret_dict = {}
            tdt.trbegin()
            id=r['id']
            delA=f"<a href='javascript:delRec({id})'>Delete</a>"
            for cn in d1list:
                #print(cn)
                ret_dict[cn] = r[cn]
                tdt.addtd(r[cn],"")
            tdt.addtd(delA,"")
            tdt.trend()
            ret_list.append(ret_dict)
        tdt.close()
        return (tdt.tstr)


