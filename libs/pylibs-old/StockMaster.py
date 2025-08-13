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
        resp["modulename"] = "StockMaster"
        resp["url"] = "/sm"

        line = {}
        line["title"] = "Stock Master"
        line["header"] = "Stock Master - Master Data Management System"
        resp["pageParam"] = line
        if req.method=="POST":
            act = req.form['act']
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
            rec = self.getStockMaster()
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
        html="""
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

    def getEditForm(self,id):
        rec =self.getRecForEdit(id)
        print(rec)
        ic = rec[0]['icCode']
        ns = rec[0]['nseCode']
        sn = rec[0]['stName']
        html=f"""
          <form id=frmMaster method="post" action="/sm" onsubmit="return save()">
            <input type="hidden" name="module" value="StockMaster"/>
            <input type="hidden" name="act" value="EditRec"/>
            <input type="hidden" name="id"/>
            <table class="table">
              <tr><td>ID</td><td><input type='text' name='txtid' value='{id}'</td></tr>
              <tr><td>ICICI Code</td><td><input type='text' name='txtic' value='{ic}' autofocus required /></td></tr>
              <tr><td>NSE Code</td><td><input type='text' name='txtnc'value='{ns}'   required /></td></tr>
              <tr><td>Stock Name</td><td><input type='text' name='txtsn' value='{sn}' required /></td><tr>
              <tr><td></td><td><input type='Submit'  value='Save'/></td></tr>
            </table>
        </form>
        """
        return html




