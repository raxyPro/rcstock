import os
if (os.name=="nt"):
    p="C:\\Users\Rampal\\Dropbox\\AppDev\\Projects\\rcpro.in\\Jobs"
else:
    p="//home//rcprhkdi//rcpro.in//jobs//"
import sys
sys.path.insert(0, p)
import pystock_conf as pConf
import mainpage as mp

class TaskMaster:
    html=""
    resp={}
    rec={}

    def PageLoad(self,req):

        resp = {}
        resp["res_code"] = 00
        resp["res_desc"] = "Success"        

        line = {}
        line["title"] = "Stock Master"
        line["header"] = "rax Stock Management System"

        resp["pageParam"] = line

        if req.method == "POST":        
            act = req.form['act']
            print(f"enter post {act}")
            if act=="AddRec":
                ic = req.form['txtic']
                self.AddRec(req)   
            if act=="EditRec":
                ic = req.form['txtic']
                self.EditRec(req)   
            if act=="DelRec":
                id = req.form['id']
                self.DelRec(id)   
        try:
            goals = self.getGoals()
            resp["goals"] = goals
            rec = self.getTasks()
            resp["data"] = rec
        except:
            resp["res_code"] = 99
            resp["res_desc"] = resp["desc"] + "Error While Getting Stock Master"

        return resp

    def AddRec(self,req):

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
            self.resp["code"] = 99
            self.resp["desc"] = str(e)
        return self.resp

    def EditRec(self,req):


        id = req.form['txtid']
        ic = req.form['txtic']
        nc = req.form['txtnc']
        sn = req.form['txtsn']
        mydb = pConf.getMSCon()
        con = mydb.cursor()
        print(ic,nc,sn)
        sql = f"update tblStockMaster  set icCode = '{ic}',nseCode='{nc}',stName='{sn}' where id={id}"
        print(sql)
        try:
            con.execute(sql)
            mydb.commit()
        except Exception as e:
            self.resp["code"] = 99
            self.resp["desc"] = str(e)
        return self.resp

    def DelRec(self,id):

        mydb = pConf.getMSCon()
        con = mydb.cursor()         
        sql = f"delete from tblStockMaster where id={id}" 
        print(sql)
        try:
            con.execute(sql)
            mydb.commit()
        except Exception as e:
            self.resp["code"] = 99
            self.resp["desc"] = str(e)
        return self.resp

    def getRecForEdit(self,id):
        
        sql= f"SELECT * from tblstockmaster where id={id}"
        mydb = pConf.getMSCon()
        con = mydb.cursor(dictionary=True) 
        con.execute(sql)
        res = con.fetchall()
        return res

    def getGoals(self):
        sql= '''
        SELECT * from tblgoals
            '''
        #print(sql)

        mydb = pConf.getMSCon()
        con = mydb.cursor(dictionary=True) 
        con.execute(sql)
        rows = con.fetchall()
        selstr = "<select><option>Select Goals</option>"
        for row in rows:
            g=row['goal']
            selstr += f"<option>>{g}</option>"
        selstr += "</select>"
        return selstr


    def getTasks(self):
        sql= '''
        SELECT * from tbltasks
            '''
        #print(sql)
        h1="id, tms, tgrp, tpr, tdesc, tname, tdate, tstatus, tremark"
        h1list = list(h1.split(",")) 
        d1="id, tms, tgrp, tpr, tdesc, tname, tdate, tstatus, tremark"
        d1list = list(d1.split(",")) 
        #for cn in d1list:
        #    print(cn)
        tdt = mp.dataTable() 
        mydb = pConf.getMSCon()
        con = mydb.cursor(dictionary=True) 
        con.execute(sql)
        res = con.fetchall()
        print(res)
        ret_list = []
        #print(res)
        tdt.th_begin()
        for h in h1list:
            tdt.addtd(h,"")
        tdt.addtd("Action","")            # add additional column
        tdt.th_end()
        for r in res:
            ret_dict = {}
            id=r['id']
            tdt.trbegin(id)
            
            delA=f"<a href='javascript:DelClick({id})'>Delete</a>"
            editA=f"<a href='javascript:EditClick({id})'>Edit</a>"
            for cn in d1list:
                print(cn)
                ret_dict[cn] = r[cn]
                tdt.addtd(r[cn],"")
            tdt.addtd(f"{delA} /  {editA}","")
            tdt.trend()
            ret_list.append(ret_dict)
        tdt.close()
        return (tdt.tstr)


