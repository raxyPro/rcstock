import os
from pydoc import html
from flask import Flask, render_template, jsonify, request
from flask_cors import CORS
from datetime import datetime

import importlib
import srv_trade as st
importlib.reload(st)

cache_dir="C:\\Users\\Hp\\Dropbox\\AppDev\\data\\cache\\ic\\"


app = Flask(__name__)
CORS(app)

st.setBreezeKey('52711205') #25-Aug-25

@app.route("/")
def home():
    now = datetime.today().strftime("%Y-%m-%d %H:%M:%S")
    return f"rax stock api , the date and time is { now}"

@app.route("/strategy")
def strategy():
    df = st.getStrategyOrders()
    html = st.make_strg_table(df)
    return html

@app.route("/exp_dates")
def exp_dates():
    df = st.get_exp_dates()
    html = st.make_exp_date_select(df)
    html = html + " <button onclick='loadoc()' class='w3-button w3-indigo'>Go</button>"
    html = html + " <span id='exp_dt_status' class='w3-text-grey'></span>"
    write_html("exp_dates", html)
    return html

@app.route("/option_chain",methods=['GET'])
def option_chain():
    act=request.args.get('action', '')
    if act == 'getoc':
        exp_dt = request.args.get('expiryDate', '')
        if not exp_dt:
            return "Expiry date is required", 400
    html= st.get_option_chain("NIFTY", exp_dt)
    print(html)
    write_html("option_chain", html)
    return html

@app.route("/open_positions")
def open_positions():

    df=st.getop()
    df=st.format_op(df)
    html=st.make_op_table(df)
    print(html)
    
    return html

@app.route("/orders")
def orders():

    df=st.getOrdersDB()
    #df=st.format_orders(df)
    html=st.make_order_table(df)
    return html


def write_html(fl, html):
    with open(os.path.join(cache_dir, f"{fl}.html"), "w") as f:
        f.write(html)


if __name__ == "__main__":
    app.run(debug=True)