"""smart - AGENTS: rule-based trading agents (no AI). Live mode and test mode are kept fully apart.

An agent = name + strategy file (agents\\<x>.py) + parameter file (agents\\<x>.json).

Strategy file interface (see agents\\agenthr.py):
    module docstring       description shown in smart (first line = title)
    prepare(df, p)         add indicator columns to one stock's candles (DataFrame ts opn hgh low cls vol);
                           use only past data (rolling windows) - no look-ahead
    on_bar(ctx)            called for every stock at every hourly candle close. ctx:
                             sym, i (index of the current candle), a (dict of numpy arrays: ts opn hgh low cls vol
                             + indicator columns - read only rows <= i), p (params), levels (your S / R lines),
                             trade (open trade dict or None)
                           returns {"alerts": [{kind, side, price, msg}], "entry": {side LONG|SHORT, sl, kind,
                             reason} or None, "exit": {reason} or None}
The engine writes alerts and trades (table only - nothing is sent to a broker), one open trade per stock per run,
entry / exit at the candle close.

Runs:  LIVE  = one permanent run per agent; Start polls tblcm_min for new closed hourly candles (latest trading day
              onward), Stop ends polling; trades / alerts carry on next start.
       TEST  = any number of runs; a date range is replayed in the background; never mixes with live.
"""
import importlib.util
import json
import threading
import time
import traceback
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

import config
import db

AGENT_DIR = config.APP_DIR / "agents"
DAY_END = (15, 30)

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS ag_agent (
  id         INT AUTO_INCREMENT PRIMARY KEY,
  name       VARCHAR(60)  NOT NULL,
  py_file    VARCHAR(120) NOT NULL COMMENT 'strategy file in trade/smart/agents',
  json_file  VARCHAR(120) NOT NULL COMMENT 'parameter file in trade/smart/agents',
  live_run   INT          NULL COMMENT 'ag_run id of the live run',
  created_at TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    """CREATE TABLE IF NOT EXISTS ag_run (
  id         INT AUTO_INCREMENT PRIMARY KEY,
  agent_id   INT          NOT NULL,
  mode       VARCHAR(4)   NOT NULL COMMENT 'live or test',
  name       VARCHAR(100) NULL,
  date_from  DATE         NULL,
  date_to    DATE         NULL,
  cur_ts     DATETIME     NULL COMMENT 'last candle processed',
  status     VARCHAR(10)  NOT NULL DEFAULT 'idle' COMMENT 'idle running done stopped error',
  msg        VARCHAR(500) NULL,
  params     MEDIUMTEXT   NULL COMMENT 'parameters used (copy of the json at start)',
  created_at TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY ix_agent (agent_id, mode)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    """CREATE TABLE IF NOT EXISTS ag_alert (
  id       INT AUTO_INCREMENT PRIMARY KEY,
  run_id   INT          NOT NULL,
  nsecode  VARCHAR(20)  NOT NULL,
  ts       DATETIME     NOT NULL COMMENT 'candle start',
  kind     VARCHAR(20)  NOT NULL,
  side     VARCHAR(5)   NULL COMMENT 'UP DOWN LONG SHORT',
  price    DECIMAL(12,2) NULL,
  msg      VARCHAR(300) NULL,
  trade_id INT          NULL,
  KEY ix_run (run_id, ts),
  KEY ix_sym (run_id, nsecode, ts)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    """CREATE TABLE IF NOT EXISTS ag_trade (
  id          INT AUTO_INCREMENT PRIMARY KEY,
  run_id      INT           NOT NULL,
  nsecode     VARCHAR(20)   NOT NULL,
  side        VARCHAR(5)    NOT NULL COMMENT 'LONG or SHORT',
  status      VARCHAR(10)   NOT NULL COMMENT 'OPEN CLOSED',
  kind        VARCHAR(20)   NULL COMMENT 'setup that opened it',
  qty         INT           NOT NULL,
  entry_ts    DATETIME      NOT NULL,
  entry_px    DECIMAL(12,2) NOT NULL,
  sl          DECIMAL(12,2) NULL COMMENT 'entry candle low (long) / high (short)',
  exit_ts     DATETIME      NULL,
  exit_px     DECIMAL(12,2) NULL,
  exit_reason VARCHAR(200)  NULL,
  pnl         DECIMAL(14,2) NULL,
  pnl_pct     DECIMAL(8,2)  NULL,
  reason      VARCHAR(300)  NULL,
  KEY ix_run (run_id, status, nsecode)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
]


def init():
    for ddl in SCHEMA:
        db.ex(ddl)
    AGENT_DIR.mkdir(exist_ok=True)
    # threads do not survive an app restart
    db.ex("UPDATE ag_run SET status='stopped', msg='stopped (smart was restarted)' WHERE status='running'")


# ---------------------------------------------------------------- files
def files(ext):
    return sorted(p.name for p in AGENT_DIR.glob(f"*.{ext}"))


def load_module(py_file):
    path = AGENT_DIR / py_file
    spec = importlib.util.spec_from_file_location(f"agent_{path.stem}_{int(path.stat().st_mtime)}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for fn in ("prepare", "on_bar"):
        if not hasattr(mod, fn):
            raise RuntimeError(f"{py_file} has no {fn}() function")
    return mod


def describe(py_file):
    """Docstring at the top of the strategy file (without importing it)."""
    try:
        import ast
        return ast.get_docstring(ast.parse((AGENT_DIR / py_file).read_text(encoding="utf-8"))) or ""
    except Exception as e:
        return f"(cannot read: {e})"


def load_params(json_file):
    return json.loads((AGENT_DIR / json_file).read_text(encoding="utf-8"))


def save_params(json_file, text):
    data = json.loads(text)                  # raises ValueError on bad JSON
    (AGENT_DIR / json_file).write_text(json.dumps(data, indent=2), encoding="utf-8")
    return data


# ---------------------------------------------------------------- agents / runs
def agents():
    return db.q("SELECT * FROM ag_agent ORDER BY id")


def agent(aid):
    return db.q1("SELECT * FROM ag_agent WHERE id=%s", (aid,))


def run(rid):
    return db.q1("SELECT * FROM ag_run WHERE id=%s", (rid,))


def create_agent(name, py_file, json_file):
    aid = db.ex("INSERT INTO ag_agent (name, py_file, json_file) VALUES (%s,%s,%s)", (name, py_file, json_file))
    rid = db.ex("INSERT INTO ag_run (agent_id, mode, name, status) VALUES (%s,'live','Live','idle')", (aid,))
    db.ex("UPDATE ag_agent SET live_run=%s WHERE id=%s", (rid, aid))
    return aid


def delete_agent(aid):
    for r in db.q("SELECT id FROM ag_run WHERE agent_id=%s", (aid,)):
        stop(r["id"])
        delete_run_data(r["id"])
    db.ex("DELETE FROM ag_run WHERE agent_id=%s", (aid,))
    db.ex("DELETE FROM ag_agent WHERE id=%s", (aid,))


def delete_run_data(rid):
    db.ex("DELETE FROM ag_alert WHERE run_id=%s", (rid,))
    db.ex("DELETE FROM ag_trade WHERE run_id=%s", (rid,))


def universe(p):
    u = p.get("universe", {})
    stocks = u.get("stocks", "ALL")
    if stocks == "ALL":
        syms = db.symbols()
    elif stocks == "FOR_TRADE":
        syms = db.for_trade()
    else:
        syms = [s.strip().upper() for s in stocks]
    ex = {s.upper() for s in u.get("exclude", [])}
    return [s for s in syms if s not in ex]


# ---------------------------------------------------------------- candles
IGNORE_DEFAULT = ["15:15"]      # the 15:15-15:30 candle is ignored everywhere (TradingView: last hourly candle 14:15)


def ignore_times(p):
    return set(p.get("data", {}).get("ignore_times", IGNORE_DEFAULT))


def _frame(rows, ignore=()):
    df = pd.DataFrame(rows, columns=["ts", "opn", "hgh", "low", "cls", "vol"])
    if df.empty:
        return df
    df["ts"] = pd.to_datetime(df["ts"])
    if ignore:
        df = df[~df["ts"].dt.strftime("%H:%M").isin(ignore)]
    for c in ("opn", "hgh", "low", "cls", "vol"):
        df[c] = pd.to_numeric(df[c], errors="coerce").astype(float)
    return df.reset_index(drop=True)


def load_bars(sym, p, date_from=None, date_to=None, upto=None, limit=None):
    d = p.get("data", {})
    src, tf = d.get("src", config.SRC), int(d.get("tf", config.TF))
    sql = "SELECT ts, opn, hgh, low, cls, vol FROM tblcm_min WHERE src=%s AND tf=%s AND nsecode=%s"
    args = [src, tf, sym]
    if date_from:
        warm = int(d.get("warmup_days", 20))
        sql += " AND ts >= %s"
        args.append(pd.Timestamp(date_from) - pd.Timedelta(days=warm * 1.6))
    if date_to:
        sql += " AND ts < %s"
        args.append(pd.Timestamp(date_to) + pd.Timedelta(days=1))
    if upto is not None:
        sql += " AND ts <= %s"
        args.append(upto)
    ign = ignore_times(p)
    for t in sorted(ign):                       # leave ignored candle times out in SQL too (LIMIT counts real candles)
        sql += " AND TIME(ts) <> %s"
        args.append(t + ":00")
    if limit:
        rows = db.q(sql + " ORDER BY ts DESC LIMIT %s", tuple(args + [int(limit)]))[::-1]
    else:
        rows = db.q(sql + " ORDER BY ts", tuple(args))
    return _frame(rows, ign)


def arrays(df):
    a = {c: df[c].to_numpy() for c in df.columns if c != "ts"}
    a["ts"] = list(df["ts"].dt.to_pydatetime())
    return a


def levels_for(sym):
    return db.levels(sym)


# ---------------------------------------------------------------- processing one candle of one stock
def open_trade(rid, sym):
    return db.q1("SELECT * FROM ag_trade WHERE run_id=%s AND nsecode=%s AND status='OPEN'", (rid, sym))


def close_trade(tr, ts, px, reason):
    sign = 1 if tr["side"] == "LONG" else -1
    pnl = round((px - tr["entry_px"]) * tr["qty"] * sign, 2)
    pct = round((px / tr["entry_px"] - 1) * 100 * sign, 2)
    db.ex("UPDATE ag_trade SET status='CLOSED', exit_ts=%s, exit_px=%s, exit_reason=%s, pnl=%s, pnl_pct=%s WHERE id=%s",
          (ts, px, reason[:200], pnl, pct, tr["id"]))


def process(rid, mod, p, sym, a, i, lv):
    """One stock, candle i (just closed). Returns list of short notes."""
    ts, close = a["ts"][i], float(a["cls"][i])
    tr = open_trade(rid, sym)
    ctx = {"sym": sym, "i": i, "a": a, "p": p, "levels": lv, "trade": tr}
    out = mod.on_bar(ctx) or {}
    notes = []
    for al in out.get("alerts", []):
        db.ex("INSERT INTO ag_alert (run_id, nsecode, ts, kind, side, price, msg) VALUES (%s,%s,%s,%s,%s,%s,%s)",
              (rid, sym, ts, al.get("kind", "?")[:20], al.get("side"), al.get("price", close), (al.get("msg") or "")[:300]))
        notes.append(f"{sym} {al.get('kind')}")
    if tr and tr["entry_ts"] < ts and out.get("exit"):
        close_trade(tr, ts, close, out["exit"].get("reason", "exit"))
        notes.append(f"{sym} EXIT {tr['side']}")
    elif not tr and out.get("entry"):
        e = out["entry"]
        side = e.get("side", "LONG")
        t = p.get("trade", {})
        if (side == "LONG" and t.get("allow_long", True)) or (side == "SHORT" and t.get("allow_short", True)):
            qty = int(float(t.get("capital_per_trade", 100000)) // close) if close else 0
            if qty >= 1:
                tid = db.ex("INSERT INTO ag_trade (run_id, nsecode, side, status, kind, qty, entry_ts, entry_px, sl, reason) "
                            "VALUES (%s,%s,%s,'OPEN',%s,%s,%s,%s,%s,%s)",
                            (rid, sym, side, e.get("kind"), qty, ts, close, e.get("sl"), (e.get("reason") or "")[:300]))
                db.ex("UPDATE ag_alert SET trade_id=%s WHERE run_id=%s AND nsecode=%s AND ts=%s AND kind=%s",
                      (tid, rid, sym, ts, e.get("kind")))
                notes.append(f"{sym} {side}")
    return notes


def skip_time(ts, p):
    return f"{ts:%H:%M}" in set(p.get("data", {}).get("skip_candles", []))


# ---------------------------------------------------------------- runners (background threads)
RUNNERS = {}


def status(rid):
    r = RUNNERS.get(rid)
    if not r:
        return {"running": False}
    return {k: r[k] for k in ("running", "done", "total", "msg", "log")}


def stop(rid):
    r = RUNNERS.get(rid)
    if r:
        r["stop"].set()


def _runner(rid, target):
    r = {"running": True, "done": 0, "total": 0, "msg": "starting", "log": [], "stop": threading.Event()}
    RUNNERS[rid] = r

    def note(t):
        r["log"] = ([f"{datetime.now():%H:%M:%S} {t}"] + r["log"])[:60]

    def wrap():
        try:
            target(r, note)
        except Exception as e:
            traceback.print_exc()
            r["msg"] = f"error: {e}"
            db.ex("UPDATE ag_run SET status='error', msg=%s WHERE id=%s", (str(e)[:500], rid))
        finally:
            r["running"] = False

    r["thread"] = threading.Thread(target=wrap, daemon=True, name=f"agent-run-{rid}")
    r["thread"].start()
    return True


def is_running(rid):
    r = RUNNERS.get(rid)
    return bool(r and r["thread"].is_alive())


# ----- TEST
def start_test(aid, date_from, date_to=None, name=None):
    ag = agent(aid)
    p = load_params(ag["json_file"])
    rid = db.ex("INSERT INTO ag_run (agent_id, mode, name, date_from, date_to, status, params) "
                "VALUES (%s,'test',%s,%s,%s,'running',%s)",
                (aid, name or f"Test {date_from} to {date_to or 'latest'}", date_from, date_to or None, json.dumps(p)))

    def go(r, note):
        mod = load_module(ag["py_file"])
        syms = universe(p)
        frames = {}
        for s in syms:
            df = load_bars(s, p, date_from=date_from, date_to=date_to)
            if df.empty:
                continue
            df = mod.prepare(df, p)
            frames[s] = (arrays(df), {t: k for k, t in enumerate(df["ts"])}, levels_for(s))
        d0 = pd.Timestamp(date_from)
        times = sorted({t for a, idx, _ in frames.values() for t in idx if t >= d0})
        r["total"] = len(times)
        for n, T in enumerate(times):
            if r["stop"].is_set():
                db.ex("UPDATE ag_run SET status='stopped', msg=%s WHERE id=%s", (f"stopped at {T}", rid))
                r["msg"] = "stopped"
                return
            for s, (a, idx, lv) in frames.items():
                k = idx.get(T)
                if k is not None:
                    process(rid, mod, p, s, a, k, lv)
            r["done"] = n + 1
            r["msg"] = f"{T:%d-%b %H:%M}"
            if n % 20 == 0:
                db.ex("UPDATE ag_run SET cur_ts=%s WHERE id=%s", (T.to_pydatetime(), rid))
        last = times[-1].to_pydatetime() if times else None
        nt = db.q1("SELECT COUNT(*) AS n FROM ag_trade WHERE run_id=%s", (rid,))["n"]
        na = db.q1("SELECT COUNT(*) AS n FROM ag_alert WHERE run_id=%s", (rid,))["n"]
        msg = f"done: {len(times)} candle times, {len(frames)} stocks, {na} alerts, {nt} trades"
        db.ex("UPDATE ag_run SET status='done', cur_ts=%s, msg=%s WHERE id=%s", (last, msg, rid))
        r["msg"] = msg

    _runner(rid, go)
    return rid


# ----- LIVE
def candle_closed(ts, now):
    end = ts + timedelta(minutes=60)
    day_end = ts.replace(hour=DAY_END[0], minute=DAY_END[1], second=0)
    return min(end, day_end) <= now


def live_step(rid, mod, p, syms, note):
    """Process every new closed candle (latest trading day onward). Returns number of candle times done."""
    rr = run(rid)
    d = p.get("data", {})
    src, tf = d.get("src", config.SRC), int(d.get("tf", config.TF))
    marks = ",".join(["%s"] * len(syms))
    last = db.q1(f"SELECT MAX(ts) AS t FROM tblcm_min WHERE src=%s AND tf=%s AND nsecode IN ({marks})",
                 (src, tf, *syms))
    if not last or not last["t"]:
        return 0
    day0 = last["t"].replace(hour=0, minute=0, second=0)
    cur = rr["cur_ts"] if rr["cur_ts"] and rr["cur_ts"] >= day0 else day0 - timedelta(seconds=1)
    ign = ignore_times(p)
    times = [x["ts"] for x in db.q(f"SELECT DISTINCT ts FROM tblcm_min WHERE src=%s AND tf=%s AND nsecode IN ({marks}) "
                                   "AND ts > %s ORDER BY ts", (src, tf, *syms, cur)) if f"{x['ts']:%H:%M}" not in ign]
    now = datetime.now()
    n = 0
    hist = int(d.get("history_bars", 300))
    for T in times:
        if not candle_closed(T, now):
            break
        for s in syms:
            df = load_bars(s, p, upto=T, limit=hist)
            if df.empty or df["ts"].iloc[-1] != pd.Timestamp(T):
                continue
            df = mod.prepare(df, p)
            for t in process(rid, mod, p, s, arrays(df), len(df) - 1, levels_for(s)):
                note(t)
        db.ex("UPDATE ag_run SET cur_ts=%s, msg=%s WHERE id=%s", (T, f"processed {T:%d-%b %H:%M}", rid))
        n += 1
    return n


def start_live(aid):
    ag = agent(aid)
    rid = ag["live_run"]
    if is_running(rid):
        return False
    p = load_params(ag["json_file"])
    db.ex("UPDATE ag_run SET status='running', params=%s, msg='started' WHERE id=%s", (json.dumps(p), rid))

    def go(r, note):
        mod = load_module(ag["py_file"])
        syms = universe(p)
        poll = int(p.get("live", {}).get("poll_seconds", 60))
        note(f"live started: {len(syms)} stocks, checking every {poll} s")
        while not r["stop"].is_set():
            n = live_step(rid, mod, p, syms, note)
            r["msg"] = f"last check {datetime.now():%H:%M:%S}" + (f", {n} new candle(s)" if n else ", no new candle")
            r["stop"].wait(poll)
        db.ex("UPDATE ag_run SET status='stopped', msg='stopped by user' WHERE id=%s", (rid,))
        note("live stopped")

    _runner(rid, go)
    return True


def manual_trade(alert_id, side, price):
    """Buy / Sell pressed on an alert. Live: entry time = latest candle of that stock; test: the alert candle.
    Returns (trade id, message)."""
    al = db.q1("SELECT * FROM ag_alert WHERE id=%s", (alert_id,))
    if not al:
        return None, "alert not found"
    rr = run(al["run_id"])
    p = json.loads(rr["params"]) if rr["params"] else load_params(agent(rr["agent_id"])["json_file"])
    t = p.get("trade", {})
    if t.get("one_open_per_stock", True) and open_trade(rr["id"], al["nsecode"]):
        return None, f"{al['nsecode']} already has an open trade in this run - close it first"
    if price <= 0:
        return None, "price must be above 0"
    qty = int(float(t.get("capital_per_trade", 100000)) // price)
    if qty < 1:
        return None, "price is above capital_per_trade"
    if rr["mode"] == "live":
        last = load_bars(al["nsecode"], p, limit=1)
        ts = last["ts"].iloc[-1].to_pydatetime() if len(last) else datetime.now().replace(microsecond=0)
    else:
        ts = al["ts"]
    side = "LONG" if side.upper() in ("BUY", "LONG") else "SHORT"
    tid = db.ex("INSERT INTO ag_trade (run_id, nsecode, side, status, kind, qty, entry_ts, entry_px, reason) "
                "VALUES (%s,%s,%s,'OPEN',%s,%s,%s,%s,%s)",
                (rr["id"], al["nsecode"], side, al["kind"], qty, ts, price,
                 f"manual {side.lower()} on alert #{al['id']}: {al['msg'] or ''}"[:300]))
    db.ex("UPDATE ag_alert SET trade_id=%s WHERE id=%s", (tid, alert_id))
    return tid, f"{al['nsecode']} {side} {qty} @ {price:g} (trade #{tid})"


def latest_close(sym, p, upto=None):
    df = load_bars(sym, p, upto=upto, limit=1)
    return float(df["cls"].iloc[-1]) if len(df) else None


# ---------------------------------------------------------------- views
def snapshot(rid, p, n_last=10):
    """Latest candle per stock (as of the run clock) + last N candles."""
    rr = run(rid)
    out = []
    for s in universe(p):
        df = load_bars(s, p, upto=rr["cur_ts"], limit=n_last + 1) if rr["cur_ts"] else load_bars(s, p, limit=n_last + 1)
        if df.empty:
            continue
        df["chg"] = (df["cls"] / df["cls"].shift(1) - 1) * 100
        rows = df.tail(n_last).to_dict("records")
        out.append({"sym": s, "last": rows[-1], "rows": rows[::-1]})
    return out


def summary(rid):
    t = db.q("SELECT * FROM ag_trade WHERE run_id=%s", (rid,))
    closed = [x for x in t if x["status"] == "CLOSED"]
    wins = [x for x in closed if (x["pnl"] or 0) > 0]
    return {"trades": len(t), "open": len(t) - len(closed), "closed": len(closed), "wins": len(wins),
            "win_rate": round(len(wins) / len(closed) * 100, 1) if closed else None,
            "pnl": round(sum(x["pnl"] or 0 for x in closed), 2),
            "pnl_pct": round(sum(x["pnl_pct"] or 0 for x in closed), 2),
            "alerts": db.q1("SELECT COUNT(*) AS n FROM ag_alert WHERE run_id=%s", (rid,))["n"]}
