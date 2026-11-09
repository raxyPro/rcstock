"""smart - trading engine shared by live mode and simulation.

One step = one hourly candle time T. For every stock set for trade (plus any stock with an open trade):
  1. auto analysis on candles up to T (no look-ahead), saved per day in sm_analysis
  2. open trade: stop loss / target checked on candle T (program rule, no AI)
  3. AI decision (BUY / WAIT for no position; HOLD / EXIT / UPDATE for an open trade), checked and applied
Trades are only written to the database - placing them with the broker is up to you.
"""
import threading
import time
import traceback
from datetime import datetime, timedelta

import ai
import analysis
import config
import db

DAY_END = (15, 30)


# ---------------------------------------------------------------- sessions
def live_session():
    return db.q1("SELECT * FROM sm_session WHERE mode='live' ORDER BY id LIMIT 1")


def sim_session(sid=None):
    """A simulation by id, or the newest active one."""
    if sid:
        return db.q1("SELECT * FROM sm_session WHERE mode='sim' AND id=%s", (sid,))
    return db.q1("SELECT * FROM sm_session WHERE mode='sim' AND status='active' ORDER BY id DESC LIMIT 1")


def active_sims():
    return db.q("SELECT * FROM sm_session WHERE mode='sim' AND status='active' ORDER BY id")


def session(sid):
    return db.q1("SELECT * FROM sm_session WHERE id=%s", (sid,))


def model_of(sess):
    if sess.get("model"):
        return sess["model"]
    return config.env("SMART_MODEL_LIVE", config.MODEL_LIVE) if sess["mode"] == "live" else \
        config.env("SMART_MODEL_SIM", config.MODEL_SIM)


def create_sim(name, start_date, model, stocks=None):
    """stocks: list of NSE codes for this simulation (empty / None = the stocks set for trade).
    Several simulations can be active at the same time."""
    return db.ex("INSERT INTO sm_session (mode, name, start_date, cur_ts, model, status, stocks) "
                 "VALUES ('sim', %s, %s, %s, %s, 'active', %s)",
                 (name, start_date, f"{start_date} 00:00:00", model, ",".join(stocks) if stocks else None))


def trade_stocks(sess):
    """Stocks this session may open trades in: its own list (simulation) or the stocks set for trade."""
    if sess.get("stocks"):
        return [x for x in sess["stocks"].split(",") if x]
    return db.for_trade()


def clock(sess):
    """Time used for manual actions: the simulation clock, or now for live."""
    if sess["mode"] == "sim":
        return sess["cur_ts"] or datetime.now()
    return datetime.now().replace(microsecond=0)


# ---------------------------------------------------------------- candles
def candle_closed(ts, now):
    end = ts + timedelta(minutes=config.TF)
    day_end = ts.replace(hour=DAY_END[0], minute=DAY_END[1], second=0)
    return min(end, day_end) <= now


def watch_list(sid):
    syms = set(trade_stocks(session(sid)))
    syms |= {r["nsecode"] for r in db.q("SELECT DISTINCT nsecode FROM sm_trade WHERE session_id=%s AND status='OPEN'",
                                        (sid,))}
    return sorted(syms)


def next_ts(sess, syms):
    if not syms:
        return None
    marks = ",".join(["%s"] * len(syms))
    args = [config.SRC, config.TF, *syms]
    sql = f"SELECT MIN(ts) AS t FROM tblcm_min WHERE src=%s AND tf=%s AND nsecode IN ({marks})"
    cur = sess["cur_ts"]
    if sess["mode"] == "live":
        # always act on the latest trading date
        last = db.q1(f"SELECT MAX(ts) AS t FROM tblcm_min WHERE src=%s AND tf=%s AND nsecode IN ({marks})", tuple(args))
        if not last or not last["t"]:
            return None
        day0 = last["t"].replace(hour=0, minute=0, second=0)
        if cur is None or cur < day0:
            cur = day0
    if cur is not None:
        sql += " AND ts > %s"
        args.append(cur)
    r = db.q1(sql, tuple(args))
    t = r["t"] if r else None
    if t is not None and sess["mode"] == "live" and not candle_closed(t, datetime.now()):
        return None
    return t


# ---------------------------------------------------------------- trades
def open_trade(sid, sym):
    return db.q1("SELECT * FROM sm_trade WHERE session_id=%s AND nsecode=%s AND status='OPEN'", (sid, sym))


def close_trade(tr, ts, px, reason, status="CLOSED"):
    pnl = round((px - tr["entry_px"]) * tr["qty"], 2) if status == "CLOSED" else None
    db.ex("UPDATE sm_trade SET status=%s, exit_ts=%s, exit_px=%s, exit_reason=%s, pnl=%s WHERE id=%s",
          (status, ts, px if status == "CLOSED" else None, reason, pnl, tr["id"]))


def log(sid, sym, ts, model, action, detail=None, reason=None, tin=None, tout=None, cost=None):
    db.ex("INSERT INTO sm_decision (session_id, nsecode, ts, model, action, detail, reason, in_tokens, out_tokens, "
          "cost_usd) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
          (sid, sym, ts, model, action, db.jdump(detail) if detail is not None else None, reason, tin, tout, cost))


def _num(v):
    try:
        return None if v is None or v == "" else round(float(v), 2)
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------- one step
def step_stock(sess, sym, T, model, strat):
    sid = sess["id"]
    bars = db.candles(sym, upto=T)
    if not bars or bars[-1]["ts"] != T:
        return None                                   # no candle for this stock at T
    bar = bars[-1]
    an = analysis.analyse(bars)
    db.ex("REPLACE INTO sm_analysis (session_id, nsecode, trade_date, ts, data) VALUES (%s,%s,%s,%s,%s)",
          (sid, sym, T.date(), T, db.jdump(an)))
    tr = open_trade(sid, sym)

    # stop loss / target on this candle (program rule)
    if tr and tr["entry_ts"] < T:
        if tr["sl"] is not None and bar["low"] <= tr["sl"]:
            px = min(bar["opn"], tr["sl"])
            close_trade(tr, T, px, "stop loss hit")
            log(sid, sym, T, "rules", "SL", reason=f"low {bar['low']} <= stop loss {tr['sl']}, closed at {px}")
            return "SL"
        if tr["target"] is not None and bar["hgh"] >= tr["target"]:
            px = max(bar["opn"], tr["target"])
            close_trade(tr, T, px, "target hit")
            log(sid, sym, T, "rules", "TARGET", reason=f"high {bar['hgh']} >= target {tr['target']}, closed at {px}")
            return "TARGET"

    stk = db.stock(sym)
    if sym not in trade_stocks(sess) and not tr:
        return None
    lv = db.levels(sym)
    msg = ai.build_user_msg(sym, bars, an, lv, stk.get("my_analysis"), tr)
    if sess["mode"] == "sim":
        return ask_user(sid, sym, T, msg, "your choice: ask a model or copy the prompt")
    if model == "fake":
        return apply_decision(sess, sym, T, bar["cls"], tr, ai.fake(an, lv, tr, bars), model)
    if model == "manual" or not config.key_for(model):
        return ask_user(sid, sym, T, msg, "manual mode" if model == "manual" else f"no {config.key_name(model)}")
    try:
        dec, tin, tout, cost = ai.ask(model, strat, msg)
    except Exception as e:
        log(sid, sym, T, model, "ERROR", reason=str(e)[:500])
        return ask_user(sid, sym, T, msg, "API not available")
    return apply_decision(sess, sym, T, bar["cls"], tr, dec, model, tin, tout, cost)


def ask_user(sid, sym, T, msg, why):
    """No API: keep the stock's prompt section; the candle waits until you paste the answer back."""
    db.ex("REPLACE INTO sm_pending (session_id, ts, nsecode, section, why) VALUES (%s,%s,%s,%s,%s)",
          (sid, T, sym, msg, why))
    return "ASK"


def apply_decision(sess, sym, T, close, tr, dec, model, tin=None, tout=None, cost=None):
    """Check an AI answer against the hard rules and write it (trade insert / update / close + decision log)."""
    sid = sess["id"]
    act = str(dec.get("action", "")).upper()
    reason = str(dec.get("reason", "") or "")
    sl, tgt = _num(dec.get("stop_loss")), _num(dec.get("target"))
    note = ""
    if tr:
        if act == "EXIT":
            close_trade(tr, T, close, "AI exit: " + reason[:180])
        elif act == "UPDATE":
            new_sl = sl if sl is not None and sl < close else tr["sl"]
            new_tg = tgt if tgt is not None and tgt > close else tr["target"]
            if (sl is not None and sl >= close) or (tgt is not None and tgt <= close):
                note = " [part rejected: stop loss must be below and target above the close]"
            db.ex("UPDATE sm_trade SET sl=%s, target=%s WHERE id=%s", (new_sl, new_tg, tr["id"]))
        elif act != "HOLD":
            note = f" [answer {act or 'missing'} not allowed with an open trade - kept as HOLD]"
            act = "HOLD"
    else:
        if act == "BUY":
            qty = int(config.CAPITAL_PER_TRADE // close) if close else 0
            if sl is None or tgt is None or not (sl < close < tgt):
                note = f" [BUY rejected: need stop loss < close {close} < target]"
                act = "WAIT"
            elif qty < 1:
                note = " [BUY rejected: price above capital per trade]"
                act = "WAIT"
            else:
                db.ex("INSERT INTO sm_trade (session_id, nsecode, side, status, qty, entry_ts, entry_px, sl, target, "
                      "ai_reason) VALUES (%s,%s,'BUY','OPEN',%s,%s,%s,%s,%s,%s)",
                      (sid, sym, qty, T, close, sl, tgt, reason))
        elif act != "WAIT":
            note = f" [answer {act or 'missing'} not allowed without a trade - kept as WAIT]"
            act = "WAIT"
    log(sid, sym, T, model, act, dec, reason + note, tin, tout, cost)
    return act


# ---------------------------------------------------------------- manual AI (copy prompt / paste answer)
def pending(sid):
    return db.q("SELECT * FROM sm_pending WHERE session_id=%s ORDER BY ts, nsecode", (sid,))


def manual_prompt(sid):
    rows = pending(sid)
    if not rows:
        return None
    return ai.manual_prompt(db.strategy()["body"], rows)


def _row(sid, sym):
    return db.q1("SELECT * FROM sm_pending WHERE session_id=%s AND nsecode=%s", (sid, sym))


def _save_prop(sid, sym, dec=None, model=None, tin=None, tout=None, cost=0.0, err=None):
    db.ex("UPDATE sm_pending SET prop=%s, prop_model=%s, prop_in=%s, prop_out=%s, prop_cost=COALESCE(prop_cost,0)+%s, "
          "prop_err=%s WHERE session_id=%s AND nsecode=%s",
          (db.jdump(dec) if dec is not None else None, model, tin, tout, cost or 0, (err or "")[:500] or None, sid, sym))


def propose(sid, sym, model):
    """Ask one model for one waiting stock; the answer is stored as a PROPOSAL (nothing is traded yet)."""
    p = _row(sid, sym)
    if not p:
        return
    if model == "fake":
        bars = db.candles(sym, upto=p["ts"])
        an = analysis.analyse(bars)
        _save_prop(sid, sym, ai.fake(an, db.levels(sym), open_trade(sid, sym), bars), "fake")
        return
    if not config.key_for(model):
        _save_prop(sid, sym, None, model, err=f"no {config.key_name(model)} - use Copy prompt or another model")
        return
    try:
        dec, tin, tout, cost = ai.ask(model, db.strategy()["body"], p["section"])
        _save_prop(sid, sym, dec, model, tin, tout, cost)
    except Exception as ex:
        _save_prop(sid, sym, None, model, err=str(ex))


def manual_answer(sid, text):
    """Pasted AI reply -> proposals for the stocks it covers. Returns (stocks, error)."""
    try:
        answers = ai.parse_manual(text)
    except ValueError as ex:
        return [], str(ex)
    got = []
    for p in pending(sid):
        dec = answers.get(p["nsecode"].upper())
        if dec is not None:
            _save_prop(sid, p["nsecode"], dec, "manual (pasted)")
            got.append(p["nsecode"])
    return got, None if got else "the reply has none of the waiting stocks"


def reject_prop(sid, sym):
    """Throw away the current proposal only; the stock stays waiting so another model / the prompt can be used."""
    p = _row(sid, sym)
    if not p or not (p["prop"] or p["prop_err"]):
        return None
    prop = __import__("json").loads(p["prop"]) if p["prop"] else {}
    log(sid, sym, p["ts"], p["prop_model"] or "manual", "REJECT", prop or None,
        f"proposal rejected by user: {prop.get('action', 'error')} - {prop.get('reason') or p['prop_err'] or ''}"[:500],
        p["prop_in"], p["prop_out"], p["prop_cost"] or None)
    db.ex("UPDATE sm_pending SET prop=NULL, prop_model=NULL, prop_in=NULL, prop_out=NULL, prop_cost=NULL, prop_err=NULL "
          "WHERE session_id=%s AND nsecode=%s", (sid, sym))
    return "REJECT"


def decide(sid, sym, accept):
    """Accept the proposal (apply it) or 'no trade' (WAIT / HOLD) - both finish the stock for this candle."""
    p = _row(sid, sym)
    if not p:
        return None
    sess = session(sid)
    T = p["ts"]
    bar = db.candles(sym, upto=T, limit=1)[-1]
    tr = open_trade(sid, sym)
    prop = __import__("json").loads(p["prop"]) if p["prop"] else None
    if accept:
        if not prop:
            return None
        act = apply_decision(sess, sym, T, bar["cls"], tr, prop, p["prop_model"] or "manual",
                             p["prop_in"], p["prop_out"], p["prop_cost"])
    else:
        why = "no trade - decided by user" + (f" (proposal {p['prop_model']}: {prop.get('action')} not taken)" if prop else "")
        act = apply_decision(sess, sym, T, bar["cls"], tr, {"action": "HOLD" if tr else "WAIT", "reason": why},
                             "user", None, None, p["prop_cost"] or None)
    db.ex("DELETE FROM sm_pending WHERE session_id=%s AND nsecode=%s", (sid, sym))
    return act


# ---------------------------------------------------------------- background "ask model" job (no hanging page)
JOBS = {}


def start_ask(sid, model, syms):
    j = JOBS.get(sid)
    if j and j["thread"].is_alive():
        return False
    j = {"model": model, "total": len(syms), "done": 0, "current": None, "cancel": False, "running": True,
         "msg": f"asking {model}"}

    def run():
        for s in syms:
            if j["cancel"]:
                j["msg"] = f"stopped after {j['done']} of {j['total']}"
                break
            j["current"] = s
            propose(sid, s, model)
            j["done"] += 1
        else:
            j["msg"] = f"{model}: {j['done']} of {j['total']} answered"
        j["running"], j["current"] = False, None

    j["thread"] = threading.Thread(target=run, daemon=True, name=f"smart-ask-{sid}")
    JOBS[sid] = j
    j["thread"].start()
    return True


def job_status(sid):
    j = JOBS.get(sid)
    if not j:
        return {"running": False}
    return {k: j[k] for k in ("model", "total", "done", "current", "running", "msg")}


def step(sid):
    """Process the next hourly candle of the session. Returns dict with what happened (None ts = nothing new)."""
    sess = session(sid)
    if not sess or sess["status"] != "active":
        return {"ts": None, "msg": "session not active"}
    syms = watch_list(sid)
    if not syms:
        return {"ts": None, "msg": "no stock set for trade"}
    if db.q1("SELECT 1 AS x FROM sm_pending WHERE session_id=%s LIMIT 1", (sid,)):
        return {"ts": None, "msg": "waiting for your decision on the current candle (accept / reject)", "waiting": True}
    T = next_ts(sess, syms)
    if T is None:
        return {"ts": None, "msg": "no new closed candle"}
    model = model_of(sess)
    strat = db.strategy()["body"]
    done = {}
    for sym in syms:
        try:
            r = step_stock(sess, sym, T, model, strat)
        except Exception as e:
            traceback.print_exc()
            log(sid, sym, T, model, "ERROR", reason=f"program error: {e}"[:500])
            r = "ERROR"
        if r:
            done[sym] = r
    db.ex("UPDATE sm_session SET cur_ts=%s WHERE id=%s", (T, sid))
    return {"ts": str(T), "msg": f"{T:%d-%b %H:%M} processed", "actions": done}


# ---------------------------------------------------------------- live poller
class LiveRunner:
    def __init__(self):
        self.thread = None
        self.stop_ev = threading.Event()
        self.status = {"running": False, "last_check": None, "last_candle": None, "msg": "stopped", "log": []}

    def _note(self, text):
        self.status["log"] = ([f"{datetime.now():%H:%M:%S} {text}"] + self.status["log"])[:50]

    def start(self):
        if self.thread and self.thread.is_alive():
            return False
        self.stop_ev.clear()
        self.thread = threading.Thread(target=self._run, daemon=True, name="smart-live")
        self.thread.start()
        self.status.update(running=True, msg="started")
        self._note("live trading started")
        return True

    def stop(self):
        self.stop_ev.set()
        self.status.update(running=False, msg="stopped")
        self._note("live trading stopped")

    def _run(self):
        sid = live_session()["id"]
        while not self.stop_ev.is_set():
            try:
                self.status["last_check"] = f"{datetime.now():%H:%M:%S}"
                while not self.stop_ev.is_set():
                    r = step(sid)
                    if not r.get("ts"):
                        self.status["msg"] = r["msg"]
                        break
                    self.status["last_candle"] = r["ts"]
                    self._note(f"{r['msg']}: " + (", ".join(f"{k} {v}" for k, v in r["actions"].items()) or "-"))
            except Exception as e:
                traceback.print_exc()
                self.status["msg"] = f"error: {e}"
                self._note(f"error: {e}")
            self.stop_ev.wait(config.POLL_SECONDS)
        self.status["running"] = False


LIVE = LiveRunner()
