# appic.py
from datetime import datetime
from flask import render_template, request

STOCK_OPTIONS = ["NIFTY", "BANKNIFTY"]

def get_stock() -> str:
    return (request.args.get("stock") or "NIFTY").upper()

def nav_items(stock: str):
    stock = stock.upper()
    # we keep stock in querystring for each nav URL
    return [
        {"label": "Chart",          "path": "/chart",          "url": f"/chart?stock={stock}"},
        {"label": "Option Chain",   "path": "/option_chain",   "url": f"/option_chain?stock={stock}"},
        {"label": "Orders",         "path": "/orders",         "url": f"/orders?stock={stock}"},
        {"label": "Open Positions", "path": "/open_positions", "url": f"/open_positions?stock={stock}"},
        {"label": "Trade",          "path": "/trade",          "url": f"/trade?stock={stock}"},
        {"label": "Strategy",       "path": "/strategy",       "url": f"/strategy?stock={stock}"},
    ]

def base_context(title: str = "rax Auto Trading", stock: str = "NIFTY") -> dict:
    return {
        "title": title,
        "now": datetime.today().strftime("%Y-%m-%d %H:%M:%S"),
        "stock": stock.upper(),
        "stock_options": STOCK_OPTIONS,
        "nav_items": nav_items(stock),
        "active_path": request.path,
    }

def render_page(template_name: str, title: str = None, **extra):
    stock = extra.pop("stock", None) or get_stock()
    ctx = base_context(title=title or "rax Auto Trading", stock=stock)
    ctx.update(extra)
    return render_template(template_name, **ctx)

def render_raw_html(content_html: str, title: str = None, **extra):
    # Use base.html and inject content via a tiny inline template approach
    # (if you prefer, create templates/raw.html)
    return render_template(
        "base.html",
        **base_context(title=title or "rax Auto Trading", stock=extra.get("stock") or get_stock()),
        _raw_content=content_html
    )
