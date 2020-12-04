import srv_rc as rc
import srv_pf as sp
import kiteApi as ka

from os import path 
from flask import Flask
from flask import request 
from flask import render_template
from flask import redirect
from flask import url_for

import mainpage as mp
import raxLibs as rLib #return object for all master classess
#import TaskMaster as tm
import HomePage as hp
#import remote_date_update as rdu

import json

app = Flask(__name__)

#---- Goals and Missions
@app.route('/')
def show_root():
   return  redirect(url_for('show_home'))

@app.route('/nse')
def show_nse():
   return render_template("nse.html")   


@app.route('/home', methods=['POST','GET'])
def show_home():
   
   hPage = hp.HomePage() #data class for home page  
   resp = hPage.PageLoad(request)


   #goPage = tm.TaskMaster() #data class for Stock Master
   #resp = goPage.PageLoad(request)


   #print(resp)
   return render_template("homepage.html",resp=resp)   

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

@app.route('/remote_update', methods=['POST'])
def remote_update():
   pass

@app.route('/srv', methods=['POST'])
def srv():
    srv = request.form['module']
    if srv=="HomePage": 
      oPage = rLib.getHomePage() #data class for Stock Master
      resp = oPage.Service(request)
      return resp

    if srv=="StockMaster": 
      oPage = rLib.getStockMaster() #data class for Stock Master
      resp = oPage.Service(request)
      return resp

    if srv=="GoalMaster": 
      oPage = rLib.getGoalMaster() #data class for Stock Master
      resp = oPage.Service(request)
      return resp

    if srv=="TradeBook": 
      oPage = rLib.getTradeBook() #data class for Stock Master
      resp = oPage.Service(request)
      return resp

    if srv=="TaskMaster": 
      oPage = rLib.getTaskMaster() #data class for Stock Master
      resp = oPage.Service(request)
      return resp

    if srv=="nse": 
      oPage = rLib.getNse() #data class for Stock Master
      resp = oPage.Service(request)
      return resp

@app.route('/test', methods=['POST','GET'])
def test():
   m=request.method
   print(f"enter the module {m}")
   if request.method == "POST":
      nm = request.form['nm']   
      print(f"the value is {nm}")
   #return "Hello World - Actually this file is being called "
   #root = path.dirname(path.relpath((__file__))) + "test" + __file__
   l = {}
   l['name']=__name__
   l['file']=__file__
   l['doc']=__doc__
   

   #l.append ( __method)
   #return str(l)
   return l
   #return render_template("test.html",title="This is Test Page")


@app.route('/ng', methods=['POST','GET'])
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

@app.route('/blog/<int:postID>')
def show_blog(postID):
   return 'Blog Number %d' % postID

@app.route('/pfng')
def show_pf():
   ac="Nilesh"
   j_pf = sp.getPortfolio(ac) #this returns all the portfolio value
   #return "This will return the portfolio data for nilesh"
   return f"{j_pf}"

@app.route('/sm', methods=['POST','GET'])
def show_sm():

   oPage = rLib.getStockMaster() 
   resp = oPage.PageLoad(request)

   #print(resp)
   return render_template("Master.html",resp=resp)   

@app.route('/tb', methods=['POST','GET'])
def show_tb():
   oPage = rLib.getTradeBook() 
   resp = oPage.PageLoad(request)
   #print(resp)
   return render_template("Master.html",resp=resp)   

@app.route('/gm' , methods=['POST','GET'])
def show_gm():
   oPage = rLib.getGoalMaster() 
   resp = oPage.PageLoad(request)
   #print(resp)
   return render_template("Master.html",resp=resp)   


@app.route('/tm' , methods=['POST','GET'])
def show_tm():
   oPage = rLib.getTaskMaster() 
   resp = oPage.PageLoad(request)
   #print(resp)
   return render_template("TaskMaster.html",resp=resp)   


@app.route('/zero_redirect' , methods=['GET'])
def kite_set():
   oKite = ka.KiteApi()
   at = request.args.get('request_token')
   if oKite.genSession(at):
      q=oKite.getTestQuote()
      return q 
   return "Count not Set Key Successfully"

@app.route('/zero_test' , methods=['GET'])
def kite_test():
   oKite = ka.KiteApi()
   q=oKite.getTestQuote()
   return q

if __name__ == "__main__":
   app.run(debug = True)
   #app.run(host='127.0.0.1', port=801)