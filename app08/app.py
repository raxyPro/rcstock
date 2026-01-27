import os
from datetime import datetime
from flask import Flask, request, jsonify
from flask_cors import CORS
import importlib
import pandas as pd

import srv_trade as st
import appic

importlib.reload(st)

cache_dir = r"C:\Users\Hp\Dropbox\AppDev\data\cache\ic"

app = Flask(__name__)
CORS(app)

st.setBreezeKey('54486854')  # 27-Jan-25


def write_html(fl, html):
    os.makedirs(cache_dir, exist_ok=True)
    with open(os.path.join(cache_dir, f"{fl}.html"), "w", encoding="utf-8") as f:
        f.write(html)


@app.route("/")
def home():
    return appic.render_page("index.html", title="Home - rax Auto Trading")


@app.route("/strategy")
def strategy():
    df = st.getStrategyOrders()
    content = st.make_strg_table(df)
    return appic.render_page("raw.html", title="Strategy - rax Auto Trading", content=content)


@app.route("/open_positions")
def open_positions():
    df = st.getop()
    df = st.format_op(df)
    content = st.make_op_table(df)
    return appic.render_page("raw.html", title="Open Positions - rax Auto Trading", content=content)


@app.route("/orders")
def orders():
    return appic.render_page("orders.html", title="Orders - rax Auto Trading")

def _jsonable_value(value):
    if value is None:
        return None
    if isinstance(value, pd.Timestamp):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    if hasattr(value, "item"):
        try:
            return value.item()
        except Exception:
            pass
    return value

def _df_to_records(df):
    if df is None or df.empty:
        return []
    df = df.where(pd.notnull(df), None)
    records = df.to_dict(orient="records")
    return [{k: _jsonable_value(v) for k, v in row.items()} for row in records]

@app.route("/orders/data")
def orders_data():
    df = st.getOrders()
    records = _df_to_records(df)
    return jsonify({"count": len(records), "orders": records})


@app.route("/option_chain", methods=["GET"])
def option_chain():
    stock = appic.get_stock()
    exp_dt = request.args.get("expiryDate", "")
    exp_df = st.get_exp_dates()
    exp_dates = exp_df["expiry_date"].tolist() if exp_df is not None and not exp_df.empty else []
    return appic.render_page(
        "option_chain.html",
        title="Option Chain - rax Auto Trading",
        stock=stock,
        exp_dt=exp_dt,
        exp_dates=exp_dates
    )

@app.route("/option_chain/data", methods=["GET"])
def option_chain_data():
    stock = appic.get_stock()
    exp_dt = request.args.get("expiryDate", "")
    if not exp_dt:
        return jsonify({"error": "expiryDate required", "rows": [], "meta": {"stock": stock}}), 400

    generic = st.get_option_chain(stock, exp_dt)
    meta = generic.get("meta", {})
    meta["generated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    generic["meta"] = meta
    return jsonify(generic)


@app.route("/chart")
def chart():
    stock = appic.get_stock()
    content = f"""
    <h5 class="fw-bold mb-2">Chart</h5>
    <div class="text-muted">Coming soon. Selected stock: <span class="fw-semibold">{stock}</span></div>
    """
    return appic.render_page("raw.html", title="Chart - rax Auto Trading", stock=stock, content=content)


@app.route("/trade")
def trade():
    stock = appic.get_stock()
    content = f"""
    <h5 class="fw-bold mb-2">Trade</h5>
    <div class="text-muted">Selected stock: <span class="fw-semibold">{stock}</span></div>
    <p class="small text-muted mb-0">Add trade forms/buttons here (server-side POST routes).</p>
    """
    return appic.render_page("raw.html", title="Trade - rax Auto Trading", stock=stock, content=content)


if __name__ == "__main__":
    app.run(debug=True)
