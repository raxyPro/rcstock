"""
Breeze terminal - a small Flask app for your ICICI Direct account.

    python app.py            # real account (connect with API key, secret and today's session token)
    python app.py --demo     # pretend market, no ICICI calls - try every screen safely
    python app.py --port 5050

Then open http://127.0.0.1:5000 . The app only listens on this computer (127.0.0.1).
"""
from __future__ import annotations

import argparse
import datetime as dt
import logging
import os
import sys
from pathlib import Path

from flask import Flask, Response, jsonify, render_template, request

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(1, str(HERE.parent))           # reuse autotrade's broker/ (rate limiter, safe SDK wrapper)

import envcfg  # noqa: E402
from service import DATA_DIR, ApiError, Service  # noqa: E402

app = Flask(__name__, template_folder=str(HERE / "templates"), static_folder=str(HERE / "static"))
svc: Service | None = None  # set in main()


def body() -> dict:
    return request.get_json(silent=True) or {}


@app.errorhandler(ApiError)
def api_error(e):
    return jsonify({"ok": False, "error": str(e)}), 400


@app.errorhandler(ValueError)
def value_error(e):
    return jsonify({"ok": False, "error": str(e)}), 400


@app.errorhandler(Exception)
def any_error(e):
    if hasattr(e, "code") and hasattr(e, "description"):        # Flask's own 404 etc.
        return jsonify({"ok": False, "error": e.description}), e.code
    logging.getLogger("terminal").exception("unhandled")
    return jsonify({"ok": False, "error": f"{type(e).__name__}: {e}"}), 500


def done(data=None, **extra):
    return jsonify({"ok": True, "data": data, **extra})


@app.get("/")
def index():
    return render_template("index.html", demo=svc.demo, data_dir=str(DATA_DIR))


# ------------------------------------------------------------------ connection
@app.get("/api/config")
def config():
    # re-read every time: a variable changed in Windows (or in .env) is picked up without a restart
    return done(svc.public_config(None if svc.demo else breeze_values()))


@app.get("/api/status")
def status():
    return done(svc.status())


@app.post("/api/connect")
def connect():
    b = body()
    vals = {} if svc.demo else breeze_values()
    # a typed value wins; a blank field falls back to the environment variable
    key, secret, token = ((b.get(f) or "").strip() or vals.get(f, ("", ""))[0] for f in envcfg.FIELDS)
    st = svc.connect(key, secret, token, bool(b.get("remember")))
    saved = False
    if b.get("save_env") and not svc.demo:           # only after a successful login
        envcfg.save_env_file({"BREEZE_API_KEY": key, "BREEZE_API_SECRET": secret, "BREEZE_SESSION_TOKEN": token}, ENV_FILE)
        saved = True
    return done(st, saved_env=str(ENV_FILE) if saved else None)


@app.post("/api/disconnect")
def disconnect():
    svc.disconnect()
    return done(svc.status())


@app.post("/api/funds")
def funds():
    return done(svc.refresh_funds())


@app.post("/api/dry_run")
def dry_run():
    svc.set_dry_run(bool(body().get("on")))
    return done(svc.status())


# ------------------------------------------------------------------ positions / trades / orders
@app.get("/api/positions")
def positions():
    return done(svc.positions())


@app.post("/api/positions/close")
def close_positions():
    return done(svc.close_positions(body().get("items") or []))


def _dates():
    today = dt.date.today()
    frm = request.args.get("from") or (today - dt.timedelta(days=7)).isoformat()
    to = request.args.get("to") or today.isoformat()
    return frm, to


@app.get("/api/trades")
def trades():
    frm, to = _dates()
    return done(svc.trades(frm, to, request.args.get("exchange", "NFO"), request.args.get("source", "icici"),
                           request.args.get("untagged") == "1"))


@app.get("/api/trades/export")
def trades_export():
    fmt = request.args.get("format", "csv").lower()
    if fmt not in ("csv", "json", "txt"):
        raise ApiError("format must be csv, json or txt")
    text, mime, ext = svc.db.export_text(fmt)
    name = f"tcode_mapping_{dt.datetime.now():%Y%m%d_%H%M}.{ext}"
    return Response(text, mimetype=mime, headers={"Content-Disposition": f'attachment; filename="{name}"'})


@app.post("/api/trades/import")
def trades_import():
    f = request.files.get("file")
    if not f:
        raise ApiError("choose a file to import")
    text = f.read().decode("utf-8-sig", errors="replace")
    mapping = svc.db.parse_mapping(text, f.filename or "")
    return done(svc.db.import_mapping(mapping, overwrite=request.form.get("overwrite") == "1"))


@app.post("/api/trades/tcode")
def assign_tcode():
    b = body()
    items = [(i["segment"], i["order_id"]) for i in b.get("items") or []]
    if not items:
        raise ApiError("select some trades first")
    return done({"updated": svc.db.assign(items, b.get("tcode"))})


# ------------------------------------------------------------------ trade analysis (tcodes)
@app.get("/api/tcodes")
def tcodes():
    return done(svc.db.tcodes())


@app.get("/api/tcodes/suggest")
def tcode_suggest():
    return done(svc.db.suggest_code(request.args.get("symbol", ""), request.args.get("day") or None))


@app.get("/api/tcodes/<path:code>")
def tcode_detail(code):
    return done(svc.db.tcode_detail(code))


@app.post("/api/tcodes/lowercase")
def tcode_lowercase():
    return done(svc.db.lowercase_all())


@app.post("/api/tcodes/create")
def tcode_create():
    b = body()
    return done(svc.db.create_tcode(b.get("code", ""), b.get("type"), b.get("status"), b.get("notes")))


@app.post("/api/tcodes")
def tcode_save():
    b = body()
    return done(svc.db.upsert_tcode(b.get("code", ""), b.get("type"), b.get("status"), b.get("notes"),
                                    b.get("new_code")))


@app.delete("/api/tcodes/<path:code>")
def tcode_delete(code):
    svc.db.delete_tcode(code)
    return done()


@app.get("/api/params")
def params():
    return done(svc.db.params())


@app.post("/api/params")
def param_add():
    b = body()
    svc.db.add_param(b.get("kind", ""), b.get("value", ""))
    return done(svc.db.params())


@app.post("/api/params/delete")
def param_delete():
    b = body()
    svc.db.delete_param(b.get("kind", ""), b.get("value", ""))
    return done(svc.db.params())


@app.get("/api/orders")
def orders():
    frm, to = _dates()
    return done(svc.orders(frm, to, request.args.get("exchange", "NFO")))


@app.post("/api/orders/cancel")
def cancel_order():
    b = body()
    return done(svc.cancel_order(b["exchange"], b["order_id"]))


@app.post("/api/orders/modify")
def modify_order():
    b = body()
    return done(svc.modify_order(b["exchange"], b["order_id"], b.get("order_type", "limit"),
                                 b.get("price", ""), b.get("qty", "")))


# ------------------------------------------------------------------ stock page
@app.get("/api/resolve")
def resolve():
    return done(svc.resolve(request.args.get("symbol", "")))


@app.get("/api/stock/<code>")
def stock(code):
    return done(svc.stock(code, request.args.get("symbol", ""), request.args.get("refresh", "")))


@app.post("/api/stock/<code>/lot")
def stock_lot(code):
    svc.set_lot(code, body().get("lot"))
    return done(svc.stock(code))


@app.get("/api/stock/<code>/chain/<expiry>")
def chain(code, expiry):
    return done(svc.chain(code, expiry, request.args.get("refresh") == "1"))


# ------------------------------------------------------------------ strategies
@app.get("/api/strategies")
def strategies():
    return done(svc.list_strategies())


@app.post("/api/strategies")
def save_strategy():
    return done(svc.upsert_strategy(body()))


@app.delete("/api/strategies/<sid>")
def delete_strategy(sid):
    svc.delete_strategy(sid)
    return done()


@app.post("/api/strategies/<sid>/copy")
def copy_strategy(sid):
    return done(svc.copy_strategy(sid))


@app.post("/api/strategies/<sid>/place")
def place_strategy(sid):
    return done(svc.place_strategy(sid))


@app.get("/api/strategies/<sid>/status")
def strategy_status(sid):
    return done(svc.strategy_status(sid))


@app.post("/api/strategies/<sid>/legs/<int:n>/modify")
def modify_leg(sid, n):
    b = body()
    return done(svc.modify_leg(sid, n, b.get("order_type", "limit"), b.get("price", "")))


@app.post("/api/strategies/<sid>/legs/<int:n>/cancel")
def cancel_leg(sid, n):
    return done(svc.cancel_leg(sid, n))


@app.post("/api/strategies/<sid>/legs/<int:n>/retry")
def retry_leg(sid, n):
    b = body()
    if b.get("order_type"):
        svc.edit_leg_before_retry(sid, n, b["order_type"], b.get("price", ""))
    return done(svc.retry_leg(sid, n))


ENV_FILE = envcfg.MAIN_ENV                      # autotrade\.env - "Save to .env" writes here
OLD_ENV_FILE = HERE / ".env"                    # the older terminal-only file, still read last


def breeze_values() -> dict[str, tuple[str, str]]:
    """{field: (value, source)} - autotrade/.env first (see envcfg.py for the order)."""
    return envcfg.resolve(OLD_ENV_FILE, svc.config if svc else None)


def auto_connect():
    """Log in at start-up when key, secret and token are all known."""
    vals = breeze_values()
    for field, var in envcfg.FIELDS.items():
        v, src = vals[field]
        print(f"  {var:<22} {'found in ' + src + ' (' + envcfg.masked(v) + ')' if v else 'NOT SET'}")
    key, secret, token = (vals[f][0] for f in envcfg.FIELDS)
    if not (key and secret and token):
        print("  not connecting at start - set the missing variable(s), or fill them in on the page")
        return
    try:
        st = svc.connect(key, secret, token, remember=False)
        name = (st.get("customer") or {}).get("idirect_user_name") or (st.get("customer") or {}).get("idirect_userid", "")
        print(f"  connected to ICICI as {name}")
    except ApiError as e:
        print(f"  could not connect at start: {e}\n  (set a fresh BREEZE_SESSION_TOKEN, or paste it on the page)")


def main():
    global svc
    ap = argparse.ArgumentParser(description="Breeze terminal")
    ap.add_argument("--demo", action="store_true", help="pretend market - no ICICI calls")
    ap.add_argument("--port", type=int, default=5000)
    ap.add_argument("--debug", action="store_true")
    ap.add_argument("--no-browser", action="store_true", help="do not open the browser")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    svc = Service(demo=args.demo)
    print(f"\n  Breeze terminal {'(DEMO - no real orders)' if args.demo else ''}")
    print(f"  open http://127.0.0.1:{args.port}   |   data folder: {DATA_DIR}")
    if not args.demo:
        auto_connect()
    print()
    if not args.no_browser:
        import threading
        import webbrowser
        threading.Timer(1.2, lambda: webbrowser.open(f"http://127.0.0.1:{args.port}")).start()
    app.run(host="127.0.0.1", port=args.port, debug=args.debug, threaded=True, use_reloader=False)


if __name__ == "__main__":
    main()
