"""
Trader - define trades in plain text, hand them to the dealer, and watch what it does.

    python trader/app.py              http://127.0.0.1:5100
    python trader/app.py --port 5101

The trades live in the rcstock database (td_trade). The dealer (dealer/dbdealer.py) runs on its own and
reads them; this app writes definitions and commands, shows the dealer's heartbeat, and can start /
stop / pause it. Database settings: DB_* environment variables, else rcstock/market/.env.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import subprocess
import sys
from pathlib import Path

from flask import Flask, jsonify, render_template, request

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

from tdef.db import DB, DBError, breeze_credentials, mask  # noqa: E402
from tdef.parser import ParseError, parse_lines, summary, validate  # noqa: E402

app = Flask(__name__, template_folder=str(HERE / "templates"), static_folder=str(HERE / "static"))
app.json.sort_keys = False                            # keep the JSON in the dealer's order (leg, side, symbol ...)
db = DB()
DEALER = ROOT / "dealer" / "dbdealer.py"
DEALER_LOG = ROOT / "dealer" / "dbdealer_console.log"


def ok(data=None, **extra):
    return jsonify({"ok": True, "data": data, **extra})


@app.errorhandler(DBError)
@app.errorhandler(ParseError)
def known_error(e):
    return jsonify({"ok": False, "error": str(e)}), 400


@app.errorhandler(Exception)
def any_error(e):
    if hasattr(e, "code") and hasattr(e, "description"):
        return jsonify({"ok": False, "error": e.description}), e.code
    logging.getLogger("trader").exception("unhandled")
    return jsonify({"ok": False, "error": f"{type(e).__name__}: {e}"}), 500


def body() -> dict:
    return request.get_json(silent=True) or {}


@app.get("/")
def index():
    return render_template("index.html", db=f"{db.cfg['database']} on {db.cfg['host']}:{db.cfg['port']}")


# ------------------------------------------------------------------ dealer
def breeze_info() -> dict:
    """What the dealer will use for ICICI right now (masked) + the login link for today's token."""
    import urllib.parse
    c = breeze_credentials(db)
    ctl = db.control()
    return {"key_set": bool(c["key"]), "secret_set": bool(c["secret"]), "key_source": c["key_source"],
            "token": mask(c["token"]), "token_source": c["token_source"],
            "trader_token_at": ctl.get("breeze_token_at") if ctl.get("breeze_token") else None,
            "login_url": f"https://api.icicidirect.com/apiuser/login?api_key={urllib.parse.quote_plus(c['key'])}" if c["key"] else ""}


@app.get("/api/status")
def status():
    return ok({"dealer": db.dealer_status(), "control": db.control(), "breeze": breeze_info(),
               "db": f"{db.cfg['database']} @ {db.cfg['host']}:{db.cfg['port']}"})


@app.post("/api/breeze_token")
def breeze_token():
    """Today's ICICI session token for the dealer (valid for today only; the dealer re-logs in within 15 s)."""
    import datetime as dt
    import re
    tok = str(body().get("token", "")).strip()
    m = re.search(r"apisession=([^&\s]+)", tok)               # a pasted redirect URL works too
    if m:
        tok = m.group(1)
    if not re.fullmatch(r"[A-Za-z0-9]{4,40}", tok):
        raise DBError("that does not look like a session token (digits/letters, or the URL with apisession=...)")
    db.set_control("breeze_token", tok)
    db.set_control("breeze_token_at", dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    db.set_control("wake", 1)
    db.event(None, "trader", "info", f"new ICICI session token {mask(tok)} given to the dealer")
    return ok(breeze_info())


@app.post("/api/dealer/start")
def dealer_start():
    b = body()
    mode = b.get("mode", "paper")
    if mode not in ("sim", "paper", "live"):
        raise DBError("mode must be sim, paper or live")
    st = db.dealer_status()
    if st and st.get("running"):
        raise DBError(f"the dealer is already running (pid {st.get('pid')}, {st.get('mode')} mode) - stop it first")
    if mode == "live" and b.get("confirm") != "LIVE":
        raise DBError("type LIVE to start a live dealer")
    interval = max(3, int(b.get("interval") or 10))
    args = [sys.executable, str(DEALER), "--mode", mode, "--interval", str(interval), "--force"]
    if mode == "live":
        args.append("--yes")
    if b.get("once"):
        args.append("--once")
    db.set_control("stop", 0)
    kw = {"cwd": str(ROOT)}
    if sys.platform == "win32":
        kw["creationflags"] = subprocess.CREATE_NEW_CONSOLE          # its own window, keeps running on its own
    else:
        kw["start_new_session"] = True
        log = open(DEALER_LOG, "a", encoding="utf-8")
        kw.update(stdout=log, stderr=subprocess.STDOUT)
    p = subprocess.Popen(args, **kw)
    db.event(None, "trader", "info", f"started the dealer ({mode}{', one cycle' if b.get('once') else ''}, pid {p.pid})")
    return ok({"pid": p.pid, "mode": mode})


@app.post("/api/dealer/stop")
def dealer_stop():
    db.set_control("stop", 1)
    db.event(None, "trader", "info", "asked the dealer to stop")
    return ok()


@app.post("/api/dealer/pause")
def dealer_pause():
    on = bool(body().get("on"))
    db.set_control("pause", 1 if on else 0)
    db.event(None, "trader", "info", "dealer paused (no new commands; exits still run)" if on else "dealer resumed")
    return ok()


@app.post("/api/dealer/wake")
def dealer_wake():
    db.set_control("wake", 1)
    return ok()


@app.post("/api/dealer/interval")
def dealer_interval():
    s = max(3, int(body().get("seconds") or 10))
    db.set_control("interval", s)
    db.event(None, "trader", "info", f"dealer interval set to {s}s")
    return ok({"seconds": s})


# ------------------------------------------------------------------ trades
@app.post("/api/parse")
def parse():
    items = parse_lines(body().get("text", ""))
    for it in items:
        it["exists"] = bool(it["tcode"] and db.exists(it["tcode"]))
    return ok(items)


@app.post("/api/trades")
def create():
    items = parse_lines(body().get("text", ""))
    out = []
    for it in items:
        if it["error"]:
            out.append({"tcode": it["tcode"], "line": it["line"], "ok": False, "error": it["error"]})
            continue
        try:
            db.create(it["tcode"], it["description"], it["definition"])
            out.append({"tcode": it["tcode"], "line": it["line"], "ok": True, "summary": it["summary"]})
        except DBError as e:
            out.append({"tcode": it["tcode"], "line": it["line"], "ok": False, "error": str(e)})
    return ok(out)


@app.get("/api/trades")
def trades():
    rows = db.trades(request.args.get("which", "active"))
    for r in rows:
        try:
            r["summary"] = summary(r["definition"])
        except Exception:  # noqa: BLE001
            r["summary"] = "(definition can't be summarised)"
    return ok(rows)


@app.get("/api/trades/<tcode>")
def trade(tcode):
    t = db.trade(tcode)
    if not t:
        raise DBError(f"{tcode} not found")
    t["events"] = db.events(tcode, limit=300)
    return ok(t)


@app.post("/api/trades/<tcode>/command")
def command(tcode):
    t = db.set_command(tcode, body().get("command", ""))
    db.set_control("wake", 1)                       # the dealer looks right away
    return ok(t)


@app.post("/api/trades/<tcode>/definition")
def definition(tcode):
    b = body()
    d = b.get("definition")
    if isinstance(d, str):
        try:
            d = json.loads(d)
        except json.JSONDecodeError as e:
            raise ParseError(f"not valid JSON: {e.msg} at line {e.lineno} column {e.colno}") from None
    cur = db.trade(tcode)
    if not cur:
        raise DBError(f"{tcode} not found")
    d["tcode"] = tcode                               # the code and the original text cannot change
    d["description"] = cur["description"]
    validate(d)
    return ok(db.update_definition(tcode, d, int(b.get("rev") or 0)))


@app.delete("/api/trades/<tcode>")
def delete(tcode):
    db.delete(tcode)
    return ok()


@app.get("/api/events")
def events():
    return ok(db.events(None, int(request.args.get("after") or 0), int(request.args.get("limit") or 150)))


def main():
    ap = argparse.ArgumentParser(description="Trader")
    ap.add_argument("--port", type=int, default=5100)
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger("mysql.connector").setLevel(logging.WARNING)
    logging.getLogger("werkzeug").setLevel(logging.WARNING)
    try:
        db.init_schema()
        print(f"\n  Trader - database {db.cfg['database']} on {db.cfg['host']}:{db.cfg['port']} (tables td_* ready)")
    except Exception as e:  # noqa: BLE001
        print(f"\n  Trader - DATABASE NOT REACHABLE: {e}\n  set DB_HOST / DB_USER / DB_PASS (or rcstock/market/.env)")
    print(f"  open http://127.0.0.1:{a.port}\n")
    if not a.no_browser:
        import threading
        import webbrowser
        threading.Timer(1.2, lambda: webbrowser.open(f"http://127.0.0.1:{a.port}")).start()
    app.run(host="127.0.0.1", port=a.port, threaded=True, use_reloader=False)


if __name__ == "__main__":
    main()
