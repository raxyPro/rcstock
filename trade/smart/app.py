"""smart - hourly stock analysis + AI trade decisions (live and simulation). Flask app.

    python app.py            (or smart.bat)  ->  http://127.0.0.1:5070
"""
import json
import sys
from datetime import date, datetime, timedelta

from flask import Flask, abort, flash, jsonify, redirect, render_template, request, url_for

import analysis
import config
import db
import engine
import report

app = Flask(__name__)
app.secret_key = "smart-local"


@app.template_filter("num")
def f_num(v, n=2):
    if v is None or v == "":
        return "-"
    try:
        return f"{float(v):,.{n}f}"
    except (TypeError, ValueError):
        return v


@app.template_filter("dt")
def f_dt(v):
    if not v:
        return "-"
    return v.strftime("%d-%b %H:%M") if isinstance(v, datetime) else str(v)


@app.context_processor
def common():
    return {"live_status": engine.LIVE.status, "cfg": config}


# ---------------------------------------------------------------- stocks
@app.route("/")
def index():
    syms = db.symbols()
    ft = db.for_trade()
    last = {}
    if ft:
        for s in ft:
            b = db.candles(s, limit=1)
            last[s] = b[-1] if b else None
    return render_template("index.html", syms=syms, for_trade=ft, last=last)


@app.route("/go")
def go():
    s = request.args.get("sym", "").strip().upper()
    return redirect(url_for("stock", sym=s)) if s else redirect(url_for("index"))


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
                           trades=trades, first=bars[0]["ts"], last=bars[-1]["ts"], syms=db.symbols())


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
    ft = 1 if request.form.get("for_trade") else 0
    notes = request.form.get("my_analysis", "")
    db.ex("INSERT INTO sm_stock (nsecode, for_trade, my_analysis) VALUES (%s,%s,%s) "
          "ON DUPLICATE KEY UPDATE for_trade=VALUES(for_trade), my_analysis=VALUES(my_analysis)", (sym, ft, notes))
    flash(f"{sym} saved" + (" - set for trade" if ft else ""))
    return redirect(url_for("stock", sym=sym))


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
    return {"sess": sess, "open_t": open_t, "decisions": last_dec, "cost": cost, "model": engine.model_of(sess),
            "watch": engine.watch_list(sid), "pend": pend, "prompt": engine.manual_prompt(sid) if pend else None,
            "models": list(config.PRICES)}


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


@app.post("/session/<int:sid>/answer")
def manual_answer(sid):
    skip = request.form.get("skip") == "1"
    done, err = engine.manual_answer(sid, request.form.get("answer", ""), skip=skip)
    if err:
        flash(f"Answer not used: {err}")
    else:
        flash(("Skipped: " if skip else "Answer applied: ") + ", ".join(f"{k} {v}" for k, v in done.items()))
    s = engine.session(sid)
    if s["mode"] == "live":
        return redirect(url_for("live"))
    return redirect(url_for("sim"))


@app.route("/api/live/status")
def live_status():
    return jsonify(engine.LIVE.status)


# ---------------------------------------------------------------- simulation
@app.route("/sim")
def sim():
    s = engine.sim_session()
    past = db.q("SELECT * FROM sm_session WHERE mode='sim' ORDER BY id DESC LIMIT 20")
    view = session_view(s) if s else {"models": list(config.PRICES)}
    return render_template("sim.html", s=s, past=past, sim_model=config.MODEL_SIM,
                           today=date.today(), last=request.args.get("last"), **view)


@app.post("/sim/new")
def sim_new():
    name = request.form.get("name", "").strip()
    d = request.form.get("start_date", "")
    model = request.form.get("model") or config.MODEL_SIM
    if not name or not d:
        flash("Give the simulation a name and a start date")
        return redirect(url_for("sim"))
    engine.create_sim(name, d, model)
    flash(f"Simulation '{name}' created from {d}. Press Start trade.")
    return redirect(url_for("sim"))


@app.post("/sim/step")
def sim_step():
    s = engine.sim_session()
    if not s:
        return redirect(url_for("sim"))
    r = engine.step(s["id"])
    msg = r["msg"]
    if r.get("actions"):
        msg += ": " + ", ".join(f"{k} {v}" for k, v in r["actions"].items())
    return redirect(url_for("sim", last=msg))


@app.post("/sim/end")
def sim_end():
    db.ex("UPDATE sm_session SET status='closed' WHERE mode='sim' AND status='active'")
    flash("Simulation ended - its reports stay available below")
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
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 5070
    print(f"smart on http://127.0.0.1:{port}  (models: live {engine.config.MODEL_LIVE}, sim {config.MODEL_SIM})")
    app.run(host="127.0.0.1", port=port, debug=False, threaded=True)
