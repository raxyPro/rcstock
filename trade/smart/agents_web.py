"""smart - Agents pages (Flask blueprint). Live and test runs are shown apart (LIVE green, TEST orange)."""
import json
from datetime import date, datetime

from flask import Blueprint, abort, flash, jsonify, redirect, render_template, request, url_for

import agent_engine as ae
import analysis
import db

bp = Blueprint("agents", __name__)


@bp.route("/agents")
def agents():
    rows = ae.agents()
    for a in rows:
        a["live"] = ae.run(a["live_run"]) if a["live_run"] else None
        a["live_running"] = ae.is_running(a["live_run"])
        a["sum"] = ae.summary(a["live_run"]) if a["live_run"] else {}
        a["tests"] = db.q("SELECT * FROM ag_run WHERE agent_id=%s AND mode='test' ORDER BY id DESC LIMIT 10", (a["id"],))
        for t in a["tests"]:
            t["running"] = ae.is_running(t["id"])
            t["sum"] = ae.summary(t["id"])
        a["desc"] = ae.describe(a["py_file"]).split("\n")[0] if (ae.AGENT_DIR / a["py_file"]).exists() else "(file missing)"
    pys = [{"name": f, "desc": ae.describe(f)} for f in ae.files("py")]
    return render_template("agents.html", agents=rows, pys=pys, jsons=ae.files("json"),
                           show_new=request.args.get("new") == "1" or not rows, today=date.today())


@bp.post("/agents/new")
def new_agent():
    name, py, js = request.form.get("name", "").strip(), request.form.get("py_file"), request.form.get("json_file")
    if not name or py not in ae.files("py") or js not in ae.files("json"):
        flash("Give a name and pick a strategy (.py) and a parameter (.json) file")
        return redirect(url_for("agents.agents", new=1))
    try:
        ae.load_params(js)
    except Exception as e:
        flash(f"{js} is not valid JSON: {e}")
        return redirect(url_for("agents.agents", new=1))
    ae.create_agent(name, py, js)
    flash(f"Agent '{name}' created")
    return redirect(url_for("agents.agents"))


@bp.post("/agent/<int:aid>/delete")
def delete_agent(aid):
    ae.delete_agent(aid)
    flash("Agent deleted with its live and test data")
    return redirect(url_for("agents.agents"))


@bp.post("/agent/<int:aid>/start")
def start(aid):
    a = ae.agent(aid) or abort(404)
    try:
        ok = ae.start_live(aid)
        flash(f"{a['name']}: LIVE started" if ok else f"{a['name']} is already running")
    except Exception as e:
        flash(f"Cannot start: {e}")
    return redirect(request.referrer or url_for("agents.agents"))


@bp.post("/agent/<int:aid>/stop")
def stop(aid):
    a = ae.agent(aid) or abort(404)
    ae.stop(a["live_run"])
    flash(f"{a['name']}: LIVE stopping (finishes the current check)")
    return redirect(request.referrer or url_for("agents.agents"))


@bp.post("/agent/<int:aid>/test")
def test(aid):
    ae.agent(aid) or abort(404)
    d0, d1 = request.form.get("date_from"), request.form.get("date_to") or None
    if not d0:
        flash("Pick a start date for the test")
        return redirect(url_for("agents.agents"))
    rid = ae.start_test(aid, d0, d1, request.form.get("name") or None)
    return redirect(url_for("agents.run_page", rid=rid))


@bp.route("/agent/<int:aid>/params", methods=["GET", "POST"])
def params(aid):
    a = ae.agent(aid) or abort(404)
    if request.method == "POST":
        try:
            ae.save_params(a["json_file"], request.form.get("body", ""))
            flash(f"{a['json_file']} saved. Restart LIVE / run a new TEST to use it.")
        except ValueError as e:
            flash(f"Not saved - JSON error: {e}")
            return render_template("agent_params.html", a=a, body=request.form.get("body", ""),
                                   desc=ae.describe(a["py_file"]), used_by=_used_by(a))
        return redirect(url_for("agents.params", aid=aid))
    body = (ae.AGENT_DIR / a["json_file"]).read_text(encoding="utf-8")
    return render_template("agent_params.html", a=a, body=body, desc=ae.describe(a["py_file"]), used_by=_used_by(a))


def _used_by(a):
    return [x["name"] for x in db.q("SELECT name FROM ag_agent WHERE json_file=%s AND id<>%s", (a["json_file"], a["id"]))]


# ---------------------------------------------------------------- run page (live or test)
@bp.route("/run/<int:rid>")
def run_page(rid):
    r = ae.run(rid) or abort(404)
    a = ae.agent(r["agent_id"])
    p = json.loads(r["params"]) if r["params"] else ae.load_params(a["json_file"])
    f_kind, f_sym, f_day = request.args.get("kind", ""), request.args.get("sym", ""), request.args.get("day", "")
    sql, args = "SELECT * FROM ag_alert WHERE run_id=%s", [rid]
    if f_kind:
        sql += " AND kind=%s"; args.append(f_kind)
    if f_sym:
        sql += " AND nsecode=%s"; args.append(f_sym)
    if f_day:
        sql += " AND DATE(ts)=%s"; args.append(f_day)
    alerts = db.q(sql + " ORDER BY ts DESC, nsecode LIMIT 500", tuple(args))
    _prefill(r, alerts, json.loads(r["params"]) if r["params"] else None)
    kinds = [x["kind"] for x in db.q("SELECT DISTINCT kind FROM ag_alert WHERE run_id=%s ORDER BY kind", (rid,))]
    syms = [x["nsecode"] for x in db.q("SELECT DISTINCT nsecode FROM ag_alert WHERE run_id=%s ORDER BY nsecode", (rid,))]
    days = [x["d"] for x in db.q("SELECT DISTINCT DATE(ts) AS d FROM ag_alert WHERE run_id=%s ORDER BY d DESC", (rid,))]
    trades = db.q("SELECT * FROM ag_trade WHERE run_id=%s ORDER BY status='OPEN' DESC, entry_ts DESC", (rid,))
    last = {}
    for t in trades:
        if t["status"] == "OPEN":
            b = db.candles(t["nsecode"], upto=r["cur_ts"], limit=1) if r["cur_ts"] else db.candles(t["nsecode"], limit=1)
            t["ltp"] = b[-1]["cls"] if b else None
            if t["ltp"] is not None:
                sign = 1 if t["side"] == "LONG" else -1
                t["upnl"] = round((t["ltp"] - t["entry_px"]) * t["qty"] * sign, 2)
                t["upct"] = round((t["ltp"] / t["entry_px"] - 1) * 100 * sign, 2)
    tab = request.args.get("tab", "alerts")
    snap = ae.snapshot(rid, p, int(p.get("data", {}).get("last_candles_view", 10))) if tab == "stocks" else []
    return render_template("agent_run.html", r=r, a=a, p=p, alerts=alerts, kinds=kinds, syms=syms, days=days,
                           trades=trades, s=ae.summary(rid), st=ae.status(rid), running=ae.is_running(rid),
                           tab=tab, snap=snap, f_kind=f_kind, f_sym=f_sym, f_day=f_day)


def _prefill(r, alerts, p):
    """Price box on each alert: live = latest close of the stock, test = the alert candle close."""
    if r["mode"] == "live":
        p = p or ae.load_params(ae.agent(r["agent_id"])["json_file"])
        cache = {}
        for x in alerts:
            if x["nsecode"] not in cache:
                cache[x["nsecode"]] = ae.latest_close(x["nsecode"], p)
            x["px"] = cache[x["nsecode"]] or x["price"]
    else:
        for x in alerts:
            x["px"] = x["price"]


@bp.route("/api/run/<int:rid>/status")
def run_status(rid):
    st = ae.status(rid)
    st["running"] = ae.is_running(rid)
    return jsonify(st)


@bp.post("/run/<int:rid>/stop")
def stop_run(rid):
    ae.stop(rid)
    return redirect(url_for("agents.run_page", rid=rid))


@bp.post("/run/<int:rid>/delete")
def delete_run(rid):
    r = ae.run(rid) or abort(404)
    if r["mode"] != "test":
        abort(400)
    ae.stop(rid)
    ae.delete_run_data(rid)
    db.ex("DELETE FROM ag_run WHERE id=%s", (rid,))
    flash("Test run deleted")
    return redirect(url_for("agents.agents"))


@bp.post("/run/<int:rid>/clear")
def clear_live(rid):
    r = ae.run(rid) or abort(404)
    if r["mode"] != "live" or ae.is_running(rid):
        flash("Stop the live agent first")
        return redirect(url_for("agents.run_page", rid=rid))
    ae.delete_run_data(rid)
    db.ex("UPDATE ag_run SET cur_ts=NULL, msg='cleared' WHERE id=%s", (rid,))
    flash("Live alerts and trades cleared")
    return redirect(url_for("agents.run_page", rid=rid))


@bp.post("/alert/<int:alid>/trade")
def alert_trade(alid):
    try:
        price = float(request.form.get("price", ""))
    except ValueError:
        flash("Enter the price")
        return redirect(request.referrer or url_for("agents.agents"))
    tid, msg = ae.manual_trade(alid, request.form.get("side", "BUY"), price)
    flash(("Trade created: " if tid else "Not traded: ") + msg)
    return redirect(request.referrer or url_for("agents.agents"))


@bp.post("/agtrade/<int:tid>/close")
def close_trade(tid):
    t = db.q1("SELECT * FROM ag_trade WHERE id=%s AND status='OPEN'", (tid,)) or abort(404)
    try:
        px = float(request.form.get("price", ""))
    except ValueError:
        flash("Enter the exit price")
        return redirect(request.referrer or url_for("agents.agents"))
    r = ae.run(t["run_id"])
    ts = r["cur_ts"] if r["mode"] == "test" and r["cur_ts"] else datetime.now().replace(microsecond=0)
    ae.close_trade(t, ts, px, "closed manually (profit / loss booked by user)")
    flash(f"{t['nsecode']} {t['side']} closed at {px}")
    return redirect(request.referrer or url_for("agents.run_page", rid=t["run_id"]))


# ---------------------------------------------------------------- chart with this run's alerts and trades
@bp.route("/run/<int:rid>/chart/<sym>")
def chart(rid, sym):
    r = ae.run(rid) or abort(404)
    a = ae.agent(r["agent_id"])
    alerts = db.q("SELECT * FROM ag_alert WHERE run_id=%s AND nsecode=%s ORDER BY ts DESC", (rid, sym))
    _prefill(r, alerts, json.loads(r["params"]) if r["params"] else None)
    trades = db.q("SELECT * FROM ag_trade WHERE run_id=%s AND nsecode=%s ORDER BY entry_ts DESC", (rid, sym))
    syms = [x["nsecode"] for x in db.q("SELECT DISTINCT nsecode FROM ag_alert WHERE run_id=%s ORDER BY nsecode", (rid,))]
    k = syms.index(sym) if sym in syms else -1
    prev_s = syms[k - 1] if k > 0 else None
    next_s = syms[k + 1] if 0 <= k < len(syms) - 1 else (syms[0] if k == -1 and syms else None)
    return render_template("agent_chart.html", r=r, a=a, sym=sym, alerts=alerts, trades=trades, syms=syms,
                           prev_s=prev_s, next_s=next_s, pos=k + 1, focus=request.args.get("ts", ""))


MARK = {"RANGE": ("#ea580c", "R"), "HAMMER": ("#16a34a", "H"), "SHOOTING_STAR": ("#dc2626", "SS"), "HANGING_MAN": ("#b91c1c", "HM"),
        "INVERTED_HAMMER": ("#15803d", "IH"), "DOJI": ("#ca8a04", "D"), "MOVE": ("#64748b", "M"),
        "SMA_CROSS": ("#2563eb", "X"), "SR_BREAK": ("#9333ea", "SR"), "SMA_TOUCH": ("#0891b2", "T")}


@bp.route("/api/run/<int:rid>/chart/<sym>")
def chart_data(rid, sym):
    r = ae.run(rid) or abort(404)
    p = json.loads(r["params"]) if r["params"] else ae.load_params(ae.agent(r["agent_id"])["json_file"])
    if r["mode"] == "test":
        df = ae.load_bars(sym, p, date_from=r["date_from"])        # test period + every candle after it (view only)
    else:
        df = ae.load_bars(sym, p, limit=400)
    bars = df.to_dict("records")
    out = analysis.chart_data(bars)
    n = int(p.get("sma", {}).get("length", 50))
    out["sma_len"] = n
    if n != 50 and len(df):
        s = df["cls"].rolling(n).mean()
        out["sma"] = [{"time": analysis.to_unix(t), "value": round(v, 2)} for t, v in zip(df["ts"], s) if v == v]
    out["levels"] = db.levels(sym)
    mk = []
    for al in db.q("SELECT * FROM ag_alert WHERE run_id=%s AND nsecode=%s", (rid, sym)):
        col, txt = MARK.get(al["kind"], ("#475569", al["kind"][:2]))
        up = al["side"] in ("UP", "LONG")
        mk.append({"time": analysis.to_unix(al["ts"]), "position": "belowBar" if up else "aboveBar",
                   "color": col, "shape": "circle", "text": txt + ("↑" if up else "↓")})
    for t in db.q("SELECT * FROM ag_trade WHERE run_id=%s AND nsecode=%s", (rid, sym)):
        lg = t["side"] == "LONG"
        mk.append({"time": analysis.to_unix(t["entry_ts"]), "position": "belowBar" if lg else "aboveBar",
                   "color": "#16a34a" if lg else "#dc2626", "shape": "arrowUp" if lg else "arrowDown",
                   "text": f"{'BUY' if lg else 'SHORT'} {t['entry_px']}"})
        if t["exit_ts"]:
            mk.append({"time": analysis.to_unix(t["exit_ts"]), "position": "aboveBar" if lg else "belowBar",
                       "color": "#0f172a", "shape": "square", "text": f"EXIT {t['exit_px']}"})
    out["markers"] = sorted(mk, key=lambda m: m["time"])
    out["test_end"] = analysis.to_unix(r["cur_ts"]) if r["mode"] == "test" and r["cur_ts"] else None
    out["test_end_txt"] = f"TEST END {r['cur_ts']:%d-%b %H:%M}" if out["test_end"] else ""
    return jsonify(out)
