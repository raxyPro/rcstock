import srv_rc as rc
import srv_pf as sp
from os import path 
from flask import Flask
from flask import request 
from flask import render_template
from flask import redirect
import mainpage as mp
import StockMaster as sm
import json

app = Flask(__name__)

#---- Goals and Missions

@app.route('/jt', methods=['GET','POST'])
def jt():

   dtMast = {}
   dtMast["title"] = "Cash Trade Book"
   dtMast["header"] = "rax Stock Management System"

   m=request.method
   if m=="GET" :
      return render_template("json_test.html",dtMast=dtMast,error={})
   if m=="POST" :
      ret = {
         "res_code":"00",
         "res_desc":"Success",
         "ret_mast":{"PageName":"JamesBond"}
      }
      return ret
   #return ret

@app.route('/srv', methods=['POST'])
def srv():
    srv = request.form['module']
    if srv=="StockMaster": 
      id = request.form['id']
      smPage = sm.StockMaster() #data class for Stock Master
      resp=smPage.getRecForEdit(id)
      print(type(resp))
      print(type(resp[0]))
      #print(json.dump(resp))
      return resp[0]

@app.route('/test', methods=['POST','GET'])
def test():
   m=request.method
   print(f"enter the module {m}")
   if request.method == "POST":
      nm = request.form['nm']   
      print(f"the value is {nm}")
   #return "Hello World - Actually this file is being called "
   #root = path.dirname(path.relpath((__file__))) + "test" + __file__
   l = []
   l.append (__name__)
   l.append (__file__)
   print(path.__doc__)
   #l.append ( __method)
   #return str(l)
   return render_template("test.html",title="This is Test Page")


@app.route('/go' , methods=['POST','GET'])
def index():
   #return "Hello World - Actually this file is being called "
   m=request.method
   print(f"enter the module {m}")
   if request.method == "POST":
      act = request.form['frmact']
      dd = request.form['txtdesc']
      print(f"enter the form {act} {dd}")
      if act=="Add":
         rc.AddTask(request.form)
   jgoal = rc.getMission()
   return render_template("go.html",tasks=jgoal)


@app.route('/', methods=['POST','GET'])
def ng():
   #return "Hello World - Actually this file is being called "
   if request.method == "GET":
      pfview = request.args.get('pfview')
      if pfview == "" or pfview is None:
         pfview = "Quick"
      #return "hi - responding to get method"
      pass
   if request.method == "POST":
      task_t = request.form['content']
      return redirect("/")

   (OPF,OPF_h,OPF_d,OPF_t) = sp.getPortfolio(pfview)
   (CPF,CPF_h,CPF_d,CPF_t) = sp.getPortfolioClosed()
   return render_template("ng.html",heads=OPF_h,cols = OPF_d, pfs = OPF,p_t=OPF_t,heads1=CPF_h,cols1 = CPF_d, pfs1 = CPF,p_t1=CPF_t)


@app.route('/pfng')
def show_pf():
   j_pf = sp.getPortfolio() #this returns all the portfolio value
   #return "This will return the portfolio data for nilesh"
   return f"{j_pf}"

@app.route('/tb')
def show_tb():
   dtTrn = sp.getTradeBook()
   dtMast = {}
   dtMast["title"] = "Cash Trade Book"
   dtMast["header"] = "rax Stock Management System"


   resp = {}
   resp["code"] = 00
   resp["desc"] = "Success"

   #print(tdata)
   #return page1.getTop()
   #return f"{page1.getTop()} {page1.getPageHead()} {tdata}  {page1.getBot()}"
   return render_template("Master.html",dtMast=dtMast,dtTrn=dtTrn,error=resp)   
   #return "This will return the portfolio data for nilesh"
   #(OPF,OPF_h,OPF_d) = sp.getTradeBook()
   #return render_template("tb.html",heads=OPF_h,cols = OPF_d, dets = OPF)   
   
@app.route('/sm', methods=['POST','GET'])
def show_sm():
   smPage = sm.StockMaster() #data class for Stock Master
   resp = smPage.PageLoad(request)
   #print(resp)
   return render_template("Master.html",resp=resp)   


if __name__ == "__main__":
   app.run(debug = True)