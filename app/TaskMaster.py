#this is copy of stockmaster 
#many enhancement will be done to make master maintenance
#more modular
#This is master version 2.0 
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
    module="TaskMaster"
    displayname="Task Master"
    tablename="tbltasks"
    url="tm"
    html=""
    resp={}
    rec={}

    def Service(self,req):
        act = req.form['act']
        if act=="SaveColData":
            d = req.form['data']
            k = req.form['key']
            return self.SaveColData(d,k)
        if act=="getAddForm":
            return self.getAddForm()
        if act=="getEditForm":
            id = req.form['id']
            print(id)
            return self.getEditForm(id)

    def SaveColData(self,data,key):
        keya = key.split("_")
        print(data,key)
        id = keya[1]
        col = keya[2]
        mydb = pConf.getMSCon()
        con = mydb.cursor()         
        sql = f"update {self.tablename} set {col}={data} where id={id}"
        print(sql)
        try:
            con.execute(sql)
            mydb.commit()
        except Exception as e:
            return str(e)
        return "Success"


    def PageLoad(self,req):
        resp = {}
        resp["res_code"] = 00
        resp["res_desc"] = "Success"  
        resp["modulename"] = self.module
        resp["url"] = self.url
        line = {}
        line["title"] = self.displayname
        line["header"] = self.displayname + " - Master Data Management System"
        resp["pageParam"] = line
        if req.method=="POST":
            act = req.form['act']
            if act=="AddRec":
                self.AddRec(req)   
            if act=="EditRec":
                self.EditRec(req)   
            if act=="DelRec":
                id = req.form['id']
                self.DelRec(id)   
        try:
            opt= self.getGoalList(1,"")
            resp["GoalsLinks"] = opt
            #print(opt)
            rec = self.getDataList()
            resp["data"] = rec

        except Exception as e:
            resp["res_code"] = 99
            resp["res_desc"] = resp["res_desc"] + f"Error While Getting {self.displayname} " + str(e)

        return resp

    def AddRec(self,req):
        #add feature not required
        #'id	tms	tgrp	tpr	tdesc	tname	tdate	tstatus	tremark	
        print("enter here")
        print(req.form)
        tms = req.form['selview']
        grp='Default'
        tpr=99
        tname = req.form['txtquicktask']
        mydb = pConf.getMSCon()
        con = mydb.cursor(prepared=True)         
        print(grp,tpr,tname)
        sql = f"INSERT INTO {self.tablename} (tms,tgrp,tpr,tname) values (%s, %s, %s,%s)" 
        print(sql)
        try:
            con.execute(sql,(tms,grp,tpr,tname))
            mydb.commit()
        except Exception as e:
            self.resp["code"] = 99
            self.resp["desc"] = str(e)
        return self.resp

    def EditRec(self,req):
        id = req.form['id']
        g = req.form['txtgoal']
        det = req.form['txtdet']
        st = req.form['selStatus']

        mydb = pConf.getMSCon()
        con = mydb.cursor()
        
        sql = f"update {self.tablename}  set goal = '{g}', det='{det}',status='{st}' where id={id}"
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
        sql = f"delete from {self.tablename} where id={id}" 
        print(sql)
        try:
            con.execute(sql)
            mydb.commit()
        except Exception as e:
            self.resp["code"] = 99
            self.resp["desc"] = str(e)
        return self.resp


    def getGoalList(self,m,v):  #m is to get the record or select and v is for the selected value
        sql= f"""
        SELECT goal from tblGoals where status='Open'
            """
        mydb = pConf.getMSCon()
        con = mydb.cursor(dictionary=True) 
        con.execute(sql)
        res = con.fetchall()

        #print(res)
        
        rethtml = "<select id='selview'>"
        for r in res:
            g = r['goal']
            s=""
            if (v==g):
                s = "selected"
            rethtml = rethtml + f"<option {s}>{g}</option>"

        rethtml = rethtml+"</select>"
        if m==1:
            return res
        if m==2:
            return rethtml
        
    def getDataList(self):
        sql= f'''
        SELECT * from {self.tablename} order by id desc
            '''
        #print(sql)
        d1="id,tms,tname,tdesc,tdate,tstatus,tgrp,tpr,tremark"
        d1list = list(d1.split(",")) 
        h1="id,Goal,Task,Description,Due,Status,Group,PR,Remark"
        h1list = list(h1.split(",")) 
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
            id=r['id']
            tdt.trbegin(id)          
            delA=f"<a href='javascript:DelClick({id})'>Delete</a>"
            editA=f"<a href='javascript:EditClick({id})'>Edit</a>"
            for cn in d1list:
                #print(cn)
                ret_dict[cn] = r[cn]
                k = "td_" + str(id).strip() + "_" + cn
                tdt.addtd_tm(r[cn],k,"")
            tdt.addtd(f"{delA}/{editA}","")
            tdt.trend()
            ret_list.append(ret_dict)
        tdt.close()
        return (tdt.tstr)

    def getAddForm(self):
        html=f"""
          <form id=frmMaster method="post" action="{self.url}" onsubmit="return save()">
            <input type="hidden" name="module" value="{self.module}"/>
            <input type="hidden" name="act" value="AddRec"/>
            <input type="hidden" name="id"/>
            
              
              {self.getGoalList(2,"")}
              <br>
              <input type='text' name='txttask' autofocus required />
              <textarea cols=40 rows=3 name=txtdesc></textarea>
              <input type='Date' name='txtdue' required />
              <br>
              <input type='Submit'  value='Save'/>
            </table>
        </form>
        """
        return html

    def getRecForEdit(self,id):
        
        sql= f"SELECT * from {self.tablename} where id={id}"
        print(sql)
        mydb = pConf.getMSCon()
        con = mydb.cursor(dictionary=True) 
        con.execute(sql)
        res = con.fetchall()
        return res

    def getEditForm(self,id):
        rec =self.getRecForEdit(id)
        print(rec)

        tms = rec[0]['tms']
        tgrp = rec[0]['tgrp']
        tpr = rec[0]['tpr']
        tdesc = rec[0]['tdesc']
        tname = rec[0]['tname']
        tdate = rec[0]['tdate']
        tstatus = rec[0]['tstatus']
        tremark = rec[0]['tremark']

        getGoalList

        
        html=f"""
          <form id=frmMaster method="post" action="{self.url}" onsubmit="return save()">
            <input type="hidden" name="module" value="{self.module}"/>
            <input type="hidden" name="act" value="EditRec"/>
            <input type="hidden" name="id" value="{id}"/>
            
            <table class="table">
              <tr><td>ID</td><td>{id}</td></tr>
              <tr><td>Goals</td><td><input type='text' name='txtgoal' value='{g}' autofocus required /></td></tr>
              <tr><td>Details</td><td><input type='text' name='txtdet' value='{d}' autofocus required /></td></tr>
              <tr><td>Status</td><td>
              <select name=selStatus><option value='Open'>Open</option><option value='Closed'>Closed</option></select>
              </td></tr>
              <tr><td></td><td>
              {rec}
              </td></tr>
              
              <tr><td></td><td><input type='Submit'  value='Save'/></td></tr>
            </table>
        </form>
        <script>
            var ele = document.getElementByName("selStatus");
            sel.value = f"'{s}'";
        </script>
        """
        return html