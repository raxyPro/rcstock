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
        if act=="getAddForm":
            return self.getAddForm()
        if act=="getEditForm":
            id = req.form['id']
            print(id)
            return self.getEditForm(id)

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
            opt= self.getGoalList()
            resp["GoalsLinks"] = opt
            #print(opt)
            rec = self.getDataList()
            resp["data"] = rec

        except Exception as e:
            resp["res_code"] = 99
            resp["res_desc"] = resp["res_desc"] + f"Error While Getting {displayname} " + str(e)

        return resp

    def AddRec(self,req):
        #add feature not required
        g = req.form['txtgoal']
        det = req.form['txtdet']
        st = req.form['selStatus']
        mydb = pConf.getMSCon()
        con = mydb.cursor(prepared=True)         
        print(g,det,st)
        sql = f"INSERT INTO {self.tablename} (goal,det,status) values (%s, %s, %s)" 
        print(sql)
        try:
            con.execute(sql,(g,det,st))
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


    def getGoalList(self):
        sql= f"""
        SELECT goal from tblGoals where status='Open'
            """
        mydb = pConf.getMSCon()
        con = mydb.cursor(dictionary=True) 
        con.execute(sql)
        res = con.fetchall()
        #print(res)
        """
        rethtml = "<select id='selview'>"
        for r in res:
            g = r['goal']
            rethtml = rethtml + f"<option>{g}</option>"

        rethtml = rethtml+"</select>"
        return rethtml
        """
        return res
    def getDataList(self):
        sql= f'''
        SELECT * from {self.tablename} order by id desc
            '''
        #print(sql)
        d1="id,tms,tgrp,tpr,tdesc,tname,tdate,tstatus,tremark"
        d1list = list(d1.split(",")) 
        h1="id,tms,tgrp,tpr,tdesc,tname,tdate,tstatus,tremark"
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
                tdt.addtd(r[cn],"")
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
            <table class="table">
              <tr><td>ID</td><td>New Record</td></tr>
              <tr><td>Goal</td><td><input type='text' name='txtgoal' autofocus required /></td></tr>
              <tr><td>Detail</td><td><input type='text' name='txtdet'  required /></td></tr>
              <tr><td>Status</td><td>
              <select name=selStatus><option value='Open'>Open</option><option value='Closed'>Closed</option></select>
              </td><tr>
              <tr><td></td><td><input type='Submit'  value='Save'/></td></tr>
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
        g = rec[0]['goal']
        d = rec[0]['det']
        s = rec[0]['status']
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




