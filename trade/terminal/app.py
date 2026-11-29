"""
Breeze terminal - a small Flask app for your ICICI Direct account.

    python app.py            # real account: pick an ICICI profile from rcstock\\libs (logged in today with libs\\login.bat)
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

from service import DATA_DIR, ApiError, NotLoggedIn, Service  # noqa: E402

app = Flask(__name__, template_folder=str(HERE / "templates"), static_folder=str(HERE / "static"))
svc: Service | None = None  # set in main()


def body() -> dict:
    return request.get_json(silent=True) or {}


@app.errorhandler(NotLoggedIn)
def not_logged_in(e):
    # the page shows the login box for this profile
    return jsonify({"ok": False, "error": str(e), "need_login": True, "profile": e.profile,
                    "login_url": e.info.get("login_url", "")}), 409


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
    # re-read every time: a login made with libs\\login.bat in the meantime shows at once
    return done(svc.public_config())


@app.get("/api/status")
def status():
    return done(svc.status())


@app.post("/api/connect")
def connect():
    """Connect with an rcstock\\libs ICICI profile that is logged in today (409 need_login if it is not)."""
    return done(svc.connect(str(body().get("profile") or "")))


@app.post("/api/login")
def login():
    """Today's token for a profile -> rcstock\\libs login (same as libs\\login.bat <profile> <token>), then connect."""
    b = body()
    return done(svc.login_profile(str(b.get("profile") or ""), str(b.get("token") or "")))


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


@app.post("/api/trades/remark")
def trade_remark():
    b = body()
    if not b.get("order_id"):
        raise ApiError("order_id is required")
    return done({"remark": svc.db.set_remark(str(b.get("segment") or "fo"), str(b["order_id"]), b.get("remark"))})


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
# ------------------------------------------------------------------ event bot (trade\eventbot) - Events tab
EVENTBOT = HERE.parent / "eventbot"
if str(EVENTBOT) not in sys.path:
    sys.path.append(str(EVENTBOT))
_bot_store = None


def bot_store():
    """The event bot of the account in use (each account has its own rules, trades and settings)."""
    global _bot_store
    if _bot_store is None or _bot_store.path != svc.acc_dir / "eventbot.db":
        from store import Store
        _bot_store = Store(path=svc.acc_dir / "eventbot.db", account=svc.account)
    return _bot_store


def _bot_alive(st: dict) -> bool:
    import time
    try:
        return st.get("running") == "1" and time.time() - float(st.get("beat") or 0) < 30
    except ValueError:
        return False


@app.get("/api/bot")
def bot_state():
    from engine import rule_text
    s = bot_store()
    st = s.status()
    st["alive"] = _bot_alive(st)
    rules = []
    for r in s.rules():
        cond, what = rule_text(r)
        rules.append({**r, "cond_text": cond, "trade_text": what})
    day = dt.date.today().isoformat()
    real, opn = s.day_pl(day)
    return done({"account": svc.account, "status": st, "settings": s.settings(), "rules": rules, "trades": s.trades(day=day),
                 "events": s.events(int(request.args.get("after") or 0), 150), "day": {"real": real, "open": opn},
                 "control": s.control()})


@app.post("/api/bot/settings")
def bot_settings():
    return done(bot_store().save_settings(body()))


@app.post("/api/bot/rule")
def bot_rule_save():
    d = body()
    if not str(d.get("sym", "")).strip():
        raise ValueError("symbol (ICICI code) is required")
    d["sym"] = str(d["sym"]).strip().upper()
    if d.get("cond_type") == "price" and not d.get("level"):
        raise ValueError("price level is required")
    r = bot_store().save_rule(d)
    if d.get("id") and d.get("rearm"):
        bot_store().update_rule(r["id"], state="armed", last_px=None)
    return done(bot_store().rule(r["id"]))


@app.post("/api/bot/rule/<int:rid>/<what>")
def bot_rule_act(rid, what):
    s = bot_store()
    if what == "delete":
        s.delete_rule(rid)
    elif what == "arm":                                   # re-enable after it fired
        s.update_rule(rid, enabled=1, state="armed", last_px=None)
    elif what == "off":
        s.update_rule(rid, enabled=0)
    elif what == "on":
        s.update_rule(rid, enabled=1)
    else:
        raise ValueError(f"unknown action {what}")
    return done(s.rule(rid))


@app.post("/api/bot/start")
def bot_start():
    import subprocess
    b = body()
    mode = "live" if b.get("mode") == "live" else "paper"
    if mode == "live" and b.get("confirm") != "LIVE":
        raise ValueError("type LIVE to start the bot with real orders")
    s = bot_store()
    if _bot_alive(s.status()):
        raise ValueError(f"the event bot of {svc.account} is already running (pid {s.status().get('pid')})")
    args = [sys.executable, str(EVENTBOT / "bot.py"), "--mode", mode, "--force"]
    if mode == "live":
        args.append("--yes")
    if svc.demo:
        args.append("--demo")
    else:
        args += ["--profile", svc.account]                              # the account whose rules are on screen
    s.take("stop")
    kw = {"cwd": str(HERE.parent)}
    if sys.platform == "win32":
        kw["creationflags"] = subprocess.CREATE_NEW_CONSOLE          # its own window, keeps running on its own
    else:
        kw["start_new_session"] = True
        log = open(svc.acc_dir / "eventbot.log", "a", encoding="utf-8")
        kw.update(stdout=log, stderr=subprocess.STDOUT)
    p = subprocess.Popen(args, **kw)
    s.event(f"terminal started the event bot ({mode}, account {svc.account}, pid {p.pid})")
    return done({"pid": p.pid, "mode": mode})


@app.post("/api/bot/<what>")
def bot_control(what):
    s = bot_store()
    if what in ("stop", "kill", "unkill", "wake"):
        s.request(what)
    elif what.startswith("close-"):
        s.request(f"close:{int(what[6:])}")
    else:
        raise ValueError(f"unknown request {what}")
    return done(s.control())


@app.post("/api/margin")
def margin():
    return done(svc.margin(body().get("legs") or []))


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


def auto_connect():
    """At start: connect with the last profile used (else IC_PROFILE) if it is logged in today in rcstock\\libs."""
    cfg = svc.public_config()
    if cfg.get("error"):
        print(f"  ICICI profiles: {cfg['error']}")
        return
    for p in cfg["profiles"]:
        state = (f"logged in {p.get('login_time', '')[:5]}" if p.get("logged_in") else "not logged in today") if p.get("ok") else p.get("error")
        print(f"  {'>' if p['profile'] == cfg['selected'] else ' '} {p['profile']:<10} {p.get('name', ''):<28} {state}")
    prof = cfg["selected"]
    if not prof:
        print("  no ICICI profile in rcstock\\libs\\broker.config")
        return
    try:
        st = svc.connect(prof)
        name = (st.get("customer") or {}).get("idirect_user_name") or (st.get("customer") or {}).get("idirect_userid", "")
        print(f"  connected to ICICI with {prof} as {name}")
    except NotLoggedIn:
        print(f"  {prof} is not logged in today - run  libs\\login.bat {prof}  (or log in on the page), then Connect")
    except ApiError as e:
        print(f"  could not connect with {prof}: {e}")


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
