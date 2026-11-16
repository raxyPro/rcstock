"""smart - hourly stock analysis + AI trade decisions (live and simulation). Flask app.

    python app.py            (or smart.bat)  ->  http://127.0.0.1:5070
"""
import json
import sys
from datetime import date, datetime, timedelta

from jinja2 import Undefined
from flask import Flask, abort, flash, jsonify, redirect, render_template, request, url_for

import ai as ai_mod
import analysis
import config
import db
import engine
import export
import report

app = Flask(__name__)
app.secret_key = "smart-local"

import agent_engine  # noqa: E402
import agents_web  # noqa: E402
app.register_blueprint(agents_web.bp)


@app.template_filter("num")
def f_num(v, n=2):
    if v is None or v == "" or isinstance(v, Undefined):
        return "-"
    try:
        return f"{float(v):,.{n}f}"
    except (TypeError, ValueError):
        return v


@app.template_filter("size")
def f_size(n):
    """characters -> '9.8k chars ~ 2.5k tokens' (about 4 characters per token)."""
    n = int(n or 0)
    k = lambda x: f"{x / 1000:.1f}k" if x >= 1000 else str(x)
    return f"{k(n)} chars ≈ {k(n // 4)} tokens"


@app.template_filter("ux")
def f_ux(v):
    return analysis.to_unix(v) if v else 0


@app.template_filter("dt")
def f_dt(v):
    if not v:
        return "-"
    return v.strftime("%d-%b %H:%M") if isinstance(v, datetime) else str(v)


@app.context_processor
def common():
    try:
        css_v = int((config.APP_DIR / "static" / "style.css").stat().st_mtime)
    except OSError:
        css_v = 0
    return {"live_status": engine.LIVE.status, "cfg": config, "css_v": css_v}


# ---------------------------------------------------------------- stocks
GROUPS_FILE = config.APP_DIR / "stock_groups.json"


def stock_groups():
    try:
        return json.loads(GROUPS_FILE.read_text(encoding="utf-8")).get("groups", {})
    except Exception as e:
        flash(f"stock_groups.json cannot be read: {e}")
        return {}


def near_levels(sym, price):
    """2 supports nearest below the price and 2 resistances nearest above (others are left alone)."""
    lv = db.levels(sym)
    sup = sorted([x for x in lv if x["kind"] == "S" and (price is None or x["price"] <= price)], key=lambda x: -x["price"])[:2]
    res = sorted([x for x in lv if x["kind"] == "R" and (price is None or x["price"] >= price)], key=lambda x: x["price"])[:2]
    return sup + [None] * (2 - len(sup)), res + [None] * (2 - len(res)), len(lv)


@app.route("/")
def index():
    groups = stock_groups()
    g = request.args.get("g") or (next(iter(groups)) if groups else "")
    have = set(db.symbols())
    ft = set(db.for_trade())
    rows = []
    for s in groups.get(g, []):
        r = {"sym": s, "ft": s in ft, "stk": db.stock(s)}
        if s not in have:
            r["err"] = f"no hourly candles in tblcm_min - load first:  runag ic-intraday --sym {s}"
        else:
            r["an"] = analysis.cross_status(db.candles(s))
            price = r["an"]["close"] if r["an"] else None
            r["sup"], r["res"], r["nlev"] = near_levels(s, price)
        rows.append(r)
    return render_template("index.html", groups=groups, g=g, rows=rows, n_ft=len(ft), syms=sorted(have))


@app.post("/api/stock/<sym>/quick")
def quick_save(sym):
    """Save one row of the Stocks list: my assessment -> sm_stock.my_analysis, S1 S2 R1 R2 -> sm_level."""
    f = request.get_json(force=True)
    for slot in ("s1", "s2", "r1", "r2"):                 # check all numbers before saving anything
        v = str(f.get(slot, "") or "").strip()
        try:
            v and float(v)
        except ValueError:
            return jsonify({"ok": False, "msg": f"{slot.upper()}: '{v}' is not a number - nothing saved"}), 400
    db.ex("INSERT INTO sm_stock (nsecode, my_analysis) VALUES (%s,%s) ON DUPLICATE KEY UPDATE my_analysis=VALUES(my_analysis)",
          (sym, f.get("note", "")))
    done = []
    for slot in ("s1", "s2", "r1", "r2"):
        kind = "S" if slot[0] == "s" else "R"
        val, lid = str(f.get(slot, "") or "").strip(), f.get(slot + "_id")
        try:
            price = float(val) if val else None
        except ValueError:
            return jsonify({"ok": False, "msg": f"{slot.upper()}: '{val}' is not a number"}), 400
        if lid and price is None:
            db.ex("DELETE FROM sm_level WHERE id=%s AND nsecode=%s", (lid, sym))
        elif lid:
            db.ex("UPDATE sm_level SET price=%s WHERE id=%s AND nsecode=%s", (price, lid, sym))
        elif price is not None:
            db.ex("INSERT INTO sm_level (nsecode, kind, price, note) VALUES (%s,%s,%s,%s)", (sym, kind, price, slot.upper()))
        if price is not None:
            done.append(f"{slot.upper()} {price:g}")
    last = db.candles(sym, limit=1)
    sup, res, n = near_levels(sym, last[-1]["cls"] if last else None)
    return jsonify({"ok": True, "msg": "saved" + (": " + ", ".join(done) if done else ""),
                    "lv": {k: ({"id": x["id"], "price": x["price"]} if x else None)
                           for k, x in zip(("s1", "s2", "r1", "r2"), sup + res)}, "nlev": n})


@app.route("/go")
def go():
    s = request.args.get("sym", "").strip().upper()
    return redirect(url_for("stock", sym=s)) if s else redirect(url_for("index"))


def stock_list():
    """All symbols with flags for the left pane: set for trade, open live / simulation trade, waiting AI answer."""
    ft = set(db.for_trade())
    live = engine.live_session()
    sims = engine.active_sims()
    lo = {r["nsecode"]: r for r in db.q("SELECT nsecode, entry_px, qty FROM sm_trade WHERE session_id=%s "
                                        "AND status='OPEN'", (live["id"],))}
    so = {}
    for r in db.q("SELECT t.nsecode, t.entry_px, t.qty, s.name AS sname FROM sm_trade t JOIN sm_session s "
                  "ON s.id=t.session_id WHERE s.mode='sim' AND s.status='active' AND t.status='OPEN'"):
        so.setdefault(r["nsecode"], []).append(r)
    sids = [live["id"]] + [x["id"] for x in sims]
    marks = ",".join(["%s"] * len(sids))
    pend = {r["nsecode"] for r in db.q(f"SELECT DISTINCT nsecode FROM sm_pending WHERE session_id IN ({marks})",
                                       tuple(sids))} if sids else set()
    rows = []
    for s in db.symbols():
        r = {"sym": s, "ft": s in ft, "live": lo.get(s), "sim": so.get(s), "ask": s in pend}
        r["grp"] = 0 if (r["live"] or r["sim"]) else 1 if r["ft"] else 2
        rows.append(r)
    rows.sort(key=lambda r: (r["grp"], r["sym"]))
    return rows


@app.route("/stock/<sym>")
def stock(sym):
    bars = db.candles(sym)
    if not bars:
        flash(f"No hourly candles for {sym} in tblcm_min (src {config.SRC}, tf {config.TF})")
        return redirect(url_for("index"))
    an = analysis.analyse(bars)
    trades = db.q("SELECT t.*, s.mode, s.name AS sname FROM sm_trade t JOIN sm_session s ON s.id=t.session_id "
                  "WHERE t.nsecode=%s AND (s.mode='live' OR s.status='active') ORDER BY t.entry_ts DESC LIMIT 20",
                  (sym,))
    return render_template("stock.html", sym=sym, an=an, stk=db.stock(sym), levels=db.levels(sym),
                           trades=trades, first=bars[0]["ts"], last=bars[-1]["ts"], slist=stock_list())


@app.route("/api/chart/<sym>")
def api_chart(sym):
    bars = db.candles(sym)
    out = analysis.chart_data(bars)
    out["levels"] = db.levels(sym)
    mk = []
    for t in db.q("SELECT t.* FROM sm_trade t JOIN sm_session s ON s.id=t.session_id "
                  "WHERE t.nsecode=%s AND (s.mode='live' OR s.status='active')", (sym,)):
        mk.append({"time": analysis.to_unix(t["entry_ts"]), "position": "belowBar", "color": "#16a34a",
                   "shape": "arrowUp", "text": f"B {t['entry_px']}"})
        if t["exit_ts"] and t["status"] == "CLOSED":
            mk.append({"time": analysis.to_unix(t["exit_ts"]), "position": "aboveBar", "color": "#dc2626",
                       "shape": "arrowDown", "text": f"S {t['exit_px']}"})
    out["markers"] = sorted(mk, key=lambda m: m["time"])
    return jsonify(out)


@app.post("/stock/<sym>/save")
def stock_save(sym):
    notes = request.form.get("my_analysis", "")
    db.ex("INSERT INTO sm_stock (nsecode, my_analysis) VALUES (%s,%s) "
          "ON DUPLICATE KEY UPDATE my_analysis=VALUES(my_analysis)", (sym, notes))
    flash(f"{sym}: analysis saved")
    return redirect(url_for("stock", sym=sym))


@app.post("/stock/<sym>/for-trade")
def stock_for_trade(sym):
    ft = 0 if db.stock(sym)["for_trade"] else 1
    db.ex("INSERT INTO sm_stock (nsecode, for_trade) VALUES (%s,%s) "
          "ON DUPLICATE KEY UPDATE for_trade=VALUES(for_trade)", (sym, ft))
    flash(f"{sym} set for trade" if ft else f"{sym} removed from trade (an open trade, if any, is still managed)")
    return redirect(url_for("stock", sym=sym))


@app.route("/stock/<sym>/export")
def stock_export(sym):
    r = export.build(sym, request.args.get("months", 3, type=int))
    if not r:
        abort(404)
    text, fname, n = r
    headers = {"Content-Type": "text/plain; charset=utf-8", "X-Candles": str(n)}
    if request.args.get("download"):
        headers["Content-Disposition"] = f'attachment; filename="{fname}"'
    return text, 200, headers


@app.post("/stock/<sym>/level")
def level_add(sym):
    kind = request.form.get("kind", "S")
    try:
        price = float(request.form.get("price", ""))
    except ValueError:
        flash("Enter a price")
        return redirect(url_for("stock", sym=sym))
    db.ex("INSERT INTO sm_level (nsecode, kind, price, note) VALUES (%s,%s,%s,%s)",
          (sym, "R" if kind == "R" else "S", price, request.form.get("note", "")[:200]))
    return redirect(url_for("stock", sym=sym))


@app.post("/level/<int:lid>/delete")
def level_del(lid):
    r = db.q1("SELECT nsecode FROM sm_level WHERE id=%s", (lid,))
    db.ex("DELETE FROM sm_level WHERE id=%s", (lid,))
    return redirect(url_for("stock", sym=r["nsecode"]) if r else url_for("index"))


@app.post("/clear-for-trade")
def clear_for_trade():
    db.ex("UPDATE sm_stock SET for_trade=0")
    flash("All stocks cleared from trade. Open trades are still managed until you close or cancel them.")
    return redirect(request.referrer or url_for("index"))


# ---------------------------------------------------------------- strategy
@app.route("/strategy", methods=["GET", "POST"])
def strategy():
    if request.method == "POST":
        body = request.form.get("body", "").strip()
        if body and body != db.strategy()["body"]:
            db.ex("INSERT INTO sm_strategy (body) VALUES (%s)", (body,))
            flash("Strategy saved as a new version")
        return redirect(url_for("strategy"))
    v = request.args.get("v", type=int)
    cur = db.q1("SELECT * FROM sm_strategy WHERE id=%s", (v,)) if v else db.strategy()
    hist = db.q("SELECT id, created_at, LEFT(body, 80) AS head FROM sm_strategy ORDER BY id DESC LIMIT 30")
    return render_template("strategy.html", cur=cur, latest=db.strategy()["id"], hist=hist,
                           frame=__import__("ai").FRAME)


# ---------------------------------------------------------------- live
def session_view(sess):
    sid = sess["id"]
    open_t = db.q("SELECT * FROM sm_trade WHERE session_id=%s AND status='OPEN' ORDER BY entry_ts", (sid,))
    for t in open_t:
        b = db.candles(t["nsecode"], upto=sess["cur_ts"], limit=1) if sess["cur_ts"] else []
        t["ltp"] = b[-1]["cls"] if b else None
        t["upnl"] = round((t["ltp"] - t["entry_px"]) * t["qty"], 2) if t["ltp"] is not None else None
    last_dec = db.q("SELECT * FROM sm_decision WHERE session_id=%s ORDER BY id DESC LIMIT 40", (sid,))
    cost = db.q1("SELECT COALESCE(SUM(cost_usd),0) AS c, COUNT(*) AS n FROM sm_decision WHERE session_id=%s", (sid,))
    pend = engine.pending(sid)
    strat = db.strategy()["body"] if pend else ""
    for p in pend:
        p["p"] = json.loads(p["prop"]) if p.get("prop") else None
        p["plen"] = len(ai_mod.manual_prompt(strat, [p]))
    pend_len = len(ai_mod.manual_prompt(strat, pend)) if pend else 0
    keys = {m: bool(config.key_for(m)) for m in config.PRICES}
    return {"sess": sess, "open_t": open_t, "decisions": last_dec, "cost": cost, "model": engine.model_of(sess),
            "watch": engine.watch_list(sid), "pend": pend, "prompt": engine.manual_prompt(sid) if pend else None,
            "models": list(config.PRICES), "keys": keys, "job": engine.job_status(sid), "pend_len": pend_len}


@app.route("/live")
def live():
    return render_template("live.html", **session_view(engine.live_session()))


@app.post("/live/start")
def live_start():
    engine.LIVE.start()
    return redirect(url_for("live"))


@app.post("/live/stop")
def live_stop():
    engine.LIVE.stop()
    return redirect(url_for("live"))


@app.post("/live/model")
def live_model():
    m = request.form.get("model") or None
    db.ex("UPDATE sm_session SET model=%s WHERE mode='live'", (None if m == "settings" else m,))
    flash(f"Live model: {m if m and m != 'settings' else config.MODEL_LIVE + ' (settings)'}")
    return redirect(url_for("live"))


def _back(sid):
    s = engine.session(sid)
    if s and s["mode"] == "live":
        return redirect(url_for("live", _anchor="manual"))
    return redirect(url_for("sim", id=sid, _anchor="manual"))


@app.post("/session/<int:sid>/answer")
def manual_answer(sid):
    got, err = engine.manual_answer(sid, request.form.get("answer", ""))
    flash(f"Pasted answer not used: {err}" if err else f"Pasted answer saved as proposal for: {', '.join(got)}")
    return _back(sid)


@app.post("/session/<int:sid>/ask")
def ask_model(sid):
    model = request.form.get("model", "")
    syms = request.form.getlist("sel") or [p["nsecode"] for p in engine.pending(sid)]
    if model not in config.PRICES or model == "manual":
        flash("Pick a model (or use Copy prompt for manual)")
    elif not engine.start_ask(sid, model, syms):
        flash("A model is still working - wait or press Stop")
    return _back(sid)


@app.post("/session/<int:sid>/stop-ask")
def stop_ask(sid):
    j = engine.JOBS.get(sid)
    if j:
        j["cancel"] = True
    return _back(sid)


@app.route("/api/session/<int:sid>/job")
def job(sid):
    return jsonify(engine.job_status(sid))


@app.post("/session/<int:sid>/decide")
def decide(sid):
    """what: accept (apply proposal), reject (drop proposal, stock stays), skip (no trade: WAIT / HOLD)."""
    what = request.form.get("what")
    sym = request.form.get("sym")                          # one stock, or empty = all
    j = engine.JOBS.get(sid)
    if j and j["thread"].is_alive():
        flash("A model is still working - wait or press Stop first")
        return _back(sid)
    rows = [p for p in engine.pending(sid) if not sym or p["nsecode"] == sym]
    done, skipped = {}, []
    for p in rows:
        if what == "accept":
            if not p["prop"]:
                skipped.append(p["nsecode"])
                continue
            done[p["nsecode"]] = engine.decide(sid, p["nsecode"], True)
        elif what == "reject":
            if engine.reject_prop(sid, p["nsecode"]):
                done[p["nsecode"]] = "proposal removed"
        elif what == "skip":
            done[p["nsecode"]] = engine.decide(sid, p["nsecode"], False)
    label = {"accept": "Accepted", "reject": "Rejected (stock still waiting)", "skip": "No trade"}.get(what, what)
    msg = f"{label}: " + (", ".join(f"{k} {v}" for k, v in done.items()) or "-")
    if skipped:
        msg += f" · no proposal yet: {', '.join(skipped)}"
    flash(msg)
    return _back(sid)


@app.route("/session/<int:sid>/prompt")
def prompt_text(sid):
    rows = [p for p in engine.pending(sid) if not request.args.get("sym") or p["nsecode"] == request.args["sym"]]
    return (__import__("ai").manual_prompt(db.strategy()["body"], rows) if rows else ""), 200, \
        {"Content-Type": "text/plain; charset=utf-8"}


@app.route("/api/live/status")
def live_status():
    return jsonify(engine.LIVE.status)


# ---------------------------------------------------------------- simulation
@app.route("/sim")
def sim():
    sims = engine.active_sims()
    sid = request.args.get("id", type=int)
    s = engine.sim_session(sid) if sid else (sims[-1] if sims else None)
    past = db.q("SELECT * FROM sm_session WHERE mode='sim' ORDER BY id DESC LIMIT 30")
    view = session_view(s) if s else {"models": list(config.PRICES),
                                      "keys": {m: bool(config.key_for(m)) for m in config.PRICES}}
    for x in sims:
        x["waiting"] = bool(db.q1("SELECT 1 AS x FROM sm_pending WHERE session_id=%s LIMIT 1", (x["id"],)))
    return render_template("sim.html", s=s, sims=sims, past=past, sim_model=config.MODEL_SIM, all_syms=db.symbols(),
                           ft_syms=db.for_trade(), sim_stocks=engine.trade_stocks(s) if s else [],
                           show_new=request.args.get("new") == "1" or not sims,
                           today=date.today(), last=request.args.get("last"), **view)


@app.post("/sim/new")
def sim_new():
    name = request.form.get("name", "").strip()
    d = request.form.get("start_date", "")
    model = request.form.get("model") or config.MODEL_SIM
    stocks = sorted(set(request.form.getlist("stocks")))
    if not name or not d:
        flash("Give the simulation a name and a start date")
        return redirect(url_for("sim", new=1))
    if not stocks:
        flash("Tick at least one stock for the simulation")
        return redirect(url_for("sim", new=1))
    sid = engine.create_sim(name, d, model, stocks)
    flash(f"Simulation '{name}' created from {d} with {len(stocks)} stock(s). Press Start trade.")
    return redirect(url_for("sim", id=sid))


@app.post("/sim/<int:sid>/step")
def sim_step(sid):
    s = engine.sim_session(sid)
    if not s:
        return redirect(url_for("sim"))
    r = engine.step(sid)
    msg = r["msg"]
    if r.get("actions"):
        msg += ": " + ", ".join(f"{k} {v}" for k, v in r["actions"].items())
    return redirect(url_for("sim", id=sid, last=msg, _anchor="manual" if r.get("ts") else None))


@app.post("/sim/<int:sid>/end")
def sim_end(sid):
    db.ex("UPDATE sm_session SET status='closed' WHERE mode='sim' AND id=%s", (sid,))
    db.ex("DELETE FROM sm_pending WHERE session_id=%s", (sid,))
    flash("Simulation ended - its reports stay available in the list")
    return redirect(url_for("sim"))


# ---------------------------------------------------------------- trades (manual)
@app.post("/trade/<int:tid>/<what>")
def trade_action(tid, what):
    t = db.q1("SELECT * FROM sm_trade WHERE id=%s AND status='OPEN'", (tid,))
    if not t:
        abort(404)
    sess = engine.session(t["session_id"])
    ts = engine.clock(sess)
    if what == "close":
        try:
            px = float(request.form.get("price", ""))
        except ValueError:
            flash("Enter the exit price")
            return redirect(request.referrer or url_for("index"))
        engine.close_trade(t, ts, px, "closed by user")
        engine.log(sess["id"], t["nsecode"], ts, "user", "EXIT", reason=f"closed by user at {px}")
    elif what == "cancel":
        engine.close_trade(t, ts, None, "cancelled by user", status="CANCELLED")
        engine.log(sess["id"], t["nsecode"], ts, "user", "CANCEL", reason="trade cancelled by user")
    return redirect(request.referrer or url_for("index"))


# ---------------------------------------------------------------- report
@app.route("/report/<int:sid>")
def day_report(sid):
    sess = engine.session(sid) or abort(404)
    ds = report.dates(sid)
    d = request.args.get("d")
    if d:
        d = datetime.strptime(d, "%Y-%m-%d").date()
    elif ds:
        d = ds[-1]
    else:
        d = date.today()
    prev_d = max([x for x in ds if x < d], default=None)
    next_d = min([x for x in ds if x > d], default=None)
    return render_template("report.html", sess=sess, r=report.day(sid, d), dates=ds, prev_d=prev_d, next_d=next_d)


@app.route("/decision/<int:did>")
def decision(did):
    r = db.q1("SELECT * FROM sm_decision WHERE id=%s", (did,)) or abort(404)
    return jsonify({k: (str(v) if isinstance(v, (datetime, date)) else v) for k, v in r.items()})


if __name__ == "__main__":
    db.init()
    agent_engine.init()
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    port = int(args[0]) if args else 5070
    url = f"http://127.0.0.1:{port}"
    print(f"smart on {url}  (models: live {config.MODEL_LIVE}, sim {config.MODEL_SIM})")
    print("Keep this window open while you use smart - closing it stops the app.")
    if "--open" in sys.argv:
        import threading
        import webbrowser
        threading.Timer(1.5, lambda: webbrowser.open(url)).start()
    app.run(host="127.0.0.1", port=port, debug=False, threaded=True)
