import srv_pf as sp
import srv_rc as rc
from flask import Flask
from flask import render_template

app = Flask(__name__)

@app.route('/')
def index():
   #return "Hello World - Actually this file is being called "
   jgoal = rc.getMission()
   return render_template("rc.html")

@app.route('/rc')
def rcmain():
   jgoal = rc.getMission() #this returns all the portfolio value
   return f"{jgoal}"


@app.route('/ng')
def ng():
   #return "Hello World - Actually this file is being called "
   return render_template("pf2020.html")


@app.route('/pfng')
def show_pf():
   j_pf = sp.getPortfolio() #this returns all the portfolio value
   #return "This will return the portfolio data for nilesh"
   return f"{j_pf}"


if __name__ == "__main__":
   app.run(debug = True)