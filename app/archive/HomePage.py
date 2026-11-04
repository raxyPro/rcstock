import os
if (os.name=="nt"):
    p="C:\\Users\Rampal\\Dropbox\\AppDev\\Projects\\rcpro.in\\Jobs"
else:
    p="//home//rcprhkdi//rcpro.in//jobs//"
import sys
sys.path.insert(0, p)
import pystock_conf as pConf
import upd_kite_price as Job_kiteQuote
import mainpage as mp
import kiteApi as ka

class HomePage:
    html=""
    resp={}
    rec={}

    module="HomePage"

    def Service(self,req):
        act = req.form['act']
        if act=="runKitePriceUpdate":
            try:
                Job_kiteQuote.getQuote("PF")
                Job_kiteQuote.getQuote("FO")
                return "Success - Quote Updated"
            except Exception as e:
                return f"Fail - {str(e)}"

    def PageLoad(self,req):

        resp = {}
        resp["res_code"] = 00
        resp["res_desc"] = "Success"        
        resp["modulename"] = self.module
        line = {}
        line["title"] = "Home Page"
        line["header"] = "Leaders are Readers"

        resp["pageParam"] = line
        rec = {}

        #kc = ka.KiteApi()
        #q = kc.getTestQuote()
        #resp["kite_quote_test"]=q
        return resp

    def Test(self):
        return {}