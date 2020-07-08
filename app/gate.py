import srv_pf as sp
import srv_rc as rc
from os import path 
from flask import Flask
from flask import request 
from flask import render_template
from flask import redirect


app = Flask(__name__)

@app.route('/test1')
def test1():
   #return "Hello World - Actually this file is being called "
   #root = path.dirname(path.relpath((__file__))) + "test" + __file__
   l = []
   l.append (__name__)
   l.append (__file__)
   print(path.__doc__)
   #l.append ( __method)
   return str(l)
   #return render_template("testbase1.html")


@app.route('/rc')
def index():
   #return "Hello World - Actually this file is being called "
   jgoal = rc.getMission()
   return render_template("rc.html")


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
   (OPF,OPF_h,OPF_d) = sp.getTradeBook()
   #return "This will return the portfolio data for nilesh"
   return render_template("tb.html",heads=OPF_h,cols = OPF_d, dets = OPF)   
   


if __name__ == "__main__":
   app.run(debug = True)