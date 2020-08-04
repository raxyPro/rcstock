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

class TradeBook:
    module="tradebook"
    tablename="tbltradebook"
    url="/tb"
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
        line["title"] = "Trade Master"
        line["header"] = "Trade Master - Master Data Management System"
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
            rec = self.getDataList()
            resp["data"] = rec
        except Exception as e:
            resp["res_code"] = 99
            resp["res_desc"] = resp["res_desc"] + "Error While Getting Trade Book " + str(e)

        return resp

    def AddRec(self,req):
        #add feature not required
        ic = req.form['txtic']
        nc = req.form['txtnc']
        sn = req.form['txtsn']
        mydb = pConf.getMSCon()
        con = mydb.cursor(prepared=True)         
        print(ic,nc,sn)
        sql = f"INSERT INTO {tableName} (icCode,nseCode,stName) values (%s, %s, %s)" 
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



    def getDataList(self):
        sql= f'''
        SELECT * from {self.tablename} order by id desc
            '''
        #print(sql)
        d1="id,ac,tdt,ic_code,bs,tqty,bprice,tval,oref,brk"
        d1list = list(d1.split(",")) 

        h1="id,AC,Date,Code,BS,Qty,Buy At,Trade Val,Order,Brokerage"
        h1list = list(h1.split(",")) 
        #for cn in d1list:
        #    print(cn)

        tdt = mp.dataTable() 
        mydb = pConf.getMSCon()
        con = mydb.cursor(dictionary=True) 
        con.execute(sql)
        res = con.fetchall()
        ret_list = []
        print(res)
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
            tdt.addtd(f"{delA} /  {editA}","")
            tdt.trend()
            ret_list.append(ret_dict)
        tdt.close()
        return (tdt.tstr)

    def getAddForm(self):
        html="Add Feature Not Available"
        html1="""
          <form id=frmMaster method="post" action="/sm" onsubmit="return save()">
            <input type="hidden" name="module" value="StockMaster"/>
            <input type="hidden" name="act" value="AddRec"/>
            <input type="hidden" name="id"/>
            <table class="table">
              <tr><td>ID</td><td>New Record</td></tr>
              <tr><td>ICICI Code</td><td><input type='text' name='txtic' autofocus required /></td></tr>
              <tr><td>NSE Code</td><td><input type='text' name='txtnc'  required /></td></tr>
              <tr><td>Stock Name</td><td><input type='text' name='txtsn' required /></td><tr>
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
        ac = rec[0]['ac']
        html=f"""
          <form id=frmMaster method="post" action="{self.url}" onsubmit="return save()">
            <input type="hidden" name="module" value="{self.module}"/>
            <input type="hidden" name="act" value="EditRec"/>
            <input type="hidden" name="id"/>
            <table class="table">
              <tr><td>ID</td><td><input type='text' name='txtid' value='{id}'</td></tr>
              <tr><td>ICICI Code</td><td><input type='text' name='txtac' value='{ac}' autofocus required /></td></tr>
              <tr><td></td><td>
              {rec}
              </td></tr>
              
              <tr><td></td><td><input type='Submit'  value='Save'/></td></tr>
            </table>
        </form>
        """
        return html




