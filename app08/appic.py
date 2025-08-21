from flask import Flask, render_template, jsonify
from flask_cors import CORS
from datetime import datetime

import importlib
import srv_trade as st
importlib.reload(st)



app = Flask(__name__)
CORS(app)

#st.setBreezeKey('52674183')

@app.route("/")
def home():
    now = datetime.today().strftime("%Y-%m-%d %H:%M:%S")
    return f"rax stock api , the date and time is { now}"



@app.route("/exp_dates")
def exp_dates():
    df = st.get_exp_dates()
    html = st.make_exp_date_select(df)
    html = html + " <button onclick='loadoc()' class='w3-button w3-indigo'>Go</button>"
    print(html)
    return html

@app.route("/option_chain")
def option_chain():

    html= st.get_option_chain()
    
    return html

@app.route("/op")
def open_positions():

    df=st.getop()
    df=st.format_op(df)
    html=st.make_op_table(df)
    print(html)
    return html

@app.route("/orders")
def orders():

    df=st.getOrders()
    df=st.format_orders(df)
    html=st.make_order_table(df)
    return html






if __name__ == "__main__":
    app.run(debug=True)