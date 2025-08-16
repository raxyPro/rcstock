from flask import Flask, render_template, jsonify
from flask_cors import CORS
from datetime import datetime


app = Flask(__name__)
CORS(app)


@app.route("/")
def home():
    now = datetime.today().strftime("%Y-%m-%d %H:%M:%S")
    return f"rax stock api , the date and time is { now}"



@app.route("/exp_dates")
def exp_dates():
    exp_dates = get_exp_dates()
    return jsonify(exp_dates)

@app.route("/open_positions")
def open_positions():
    import importlib
    import srv_trade as st
    importlib.reload(st)

    df=st.getop()
    df=st.format_op(df)
    html=st.make_op_table(df)
    print(html)
    return html

@app.route("/orders")
def orders():
    import importlib
    import srv_trade as st
    importlib.reload(st)

    df=st.getOrders()
    df=st.format_orders(df)
    html=st.make_order_table(df)
    return html


def get_exp_dates():
    import importlib
    import srv_trade as st
    importlib.reload(st)
    return st.get_exp_date()




if __name__ == "__main__":
    app.run(debug=True)