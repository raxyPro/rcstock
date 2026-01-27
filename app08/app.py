import os
from flask import Flask, request
from flask_cors import CORS
import importlib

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
    df = st.getOrdersDB()
    content = st.make_order_table(df)
    return appic.render_page("raw.html", title="Orders - rax Auto Trading", content=content)


@app.route("/option_chain", methods=["GET"])
def option_chain():
    stock = appic.get_stock()
    exp_dt = request.args.get("expiryDate", "")

    if not exp_dt:
        content = """
        <h5 class="fw-bold mb-2">Option Chain</h5>
        <p class="text-muted mb-0">Pass <code>?expiryDate=YYYY-MM-DD</code> (stock is taken from dropdown).</p>
        """
        return appic.render_page("raw.html", title="Option Chain - rax Auto Trading", stock=stock, content=content)

    content = st.get_option_chain(stock, exp_dt)
    write_html("option_chain", content)
    return appic.render_page("raw.html", title="Option Chain - rax Auto Trading", stock=stock, content=content)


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
