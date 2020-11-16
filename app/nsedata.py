#pip install nsetools
import os
if (os.name=="nt"):
    p="C:\\Users\Rampal\\Dropbox\\AppDev\\Projects\\rcpro.in\\Jobs"
else:
    p="//home//rcprhkdi//rcpro.in//jobs//"
import sys
sys.path.insert(0, p)
import pystock_conf as pConf
from nsetools import Nse
class raxNSE:
    def Service(self,request):
        nse = Nse()
        act = request.form['act']
        if act == "allsymbol":
            all_stock_codes = nse.get_stock_codes()
            return all_stock_codes
    def getQuote(self,s):
        nse = Nse()
        q = nse.get_quote(s)
        return q
    def updateSymbol(self):
        mydb = pConf.getMSCon()
        con = mydb.cursor()
        nse = Nse()
        all = nse.get_stock_codes()
        all.pop('SYMBOL')
        print(all)
        for k in all:
            sql = f"select * from tblstockmaster where nseCode='{k}'" 
            con.execute(sql)
            res = con.fetchall()
            n = all[k]
            #print (res)
            if res:
                sql = f"update tblstockmaster set stName = '{n}' where nseCode='{k}'"             
                con.execute(sql)
                mydb.commit()            
                print(f"{k} Updated with {n}")
            else:
                sql = f"insert into tblstockmaster(nseCode,stName) values ('{k}','{n}')"             
                con.execute(sql)
                mydb.commit()                             
                print(f"{k} Inserted with {n}")      
    def updateFO(self):
        nse = Nse()        
        mydb = pConf.getMSCon()
        con = mydb.cursor()
        sql = "update tblstockmaster set fostock='N'"
        con.execute(sql)
        mydb.commit()
        lots=nse.get_fno_lot_sizes()
        #print(lots)
        #sql = "truncate table folots"
        for n in lots:
            l = lots[n]
            sql = f"update tblstockmaster set fostock='Y', lot = {l} where nseCode='{n}'"
            con.execute(sql)
            mydb.commit()
            print("Success ", sql)

"""        
nse = Nse()
print (nse)
q = nse.get_quote('infy')
print(q)
print(nse.get_index_list())
all_stock_codes = nse.get_stock_codes()
print(all_stock_codes)
print(nse.get_fno_lot_sizes())
"""
if __name__ == "__main__":
    nse = Nse()
    o = raxNSE()
    o.updateSymbol()
    o.updateFO()



        
    
