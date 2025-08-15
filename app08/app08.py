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
    df_op = get_open_positions()
    # Convert DataFrame to dict for JSON
    if df_op is not None and not df_op.empty:
        data = {
            "columns": list(df_op.columns),
            "values": df_op.values.tolist()
        }
    else:
        data = {"columns": [], "values": []}
    return jsonify(data)

@app.route("/orders")
def orders():
    df_orders = get_orders()
    print(df_orders)
    # Convert DataFrame to dict for JSON
    if df_orders is not None and not df_orders.empty:
        data = {
            "columns": list(df_orders.columns),
            "values": df_orders.values.tolist()
        }
    else:
        data = {"columns": [], "values": []}
    return jsonify(data)


def get_exp_dates():
    import importlib
    import srv_trade as st
    importlib.reload(st)
    return st.get_exp_date()

def get_open_positions():
    import importlib
    import srv_openpos as op
    importlib.reload(op)
    clsop = op.clsOpenPos()
    _, df_op = clsop.getSaveOP2DB()
    return df_op

def get_orders():
    import importlib
    import srv_trade as st
    importlib.reload(st)
    return st.getOrders()



if __name__ == "__main__":
    app.run(debug=True)