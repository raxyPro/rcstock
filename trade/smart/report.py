"""smart - day-end summary for a session and a trading date (works for any previous day too)."""
import json
from datetime import datetime, timedelta

import config
import db


def last_close(sym, upto):
    r = db.q1("SELECT cls FROM tblcm_min WHERE src=%s AND tf=%s AND nsecode=%s AND ts < %s ORDER BY ts DESC LIMIT 1",
              (config.SRC, config.TF, sym, upto))
    return r["cls"] if r else None


def dates(sid):
    rows = db.q("SELECT DISTINCT DATE(ts) AS d FROM sm_decision WHERE session_id=%s "
                "UNION SELECT DISTINCT DATE(entry_ts) FROM sm_trade WHERE session_id=%s ORDER BY d", (sid, sid))
    return [r["d"] for r in rows if r["d"]]


def day(sid, d):
    d0 = datetime(d.year, d.month, d.day)
    d1 = d0 + timedelta(days=1)
    trades = db.q("SELECT * FROM sm_trade WHERE session_id=%s ORDER BY entry_ts, id", (sid,))

    def open_at(t, x):
        return x["entry_ts"] < t and (x["exit_ts"] is None or x["exit_ts"] >= t)

    bod = [x for x in trades if open_at(d0, x)]
    new = [x for x in trades if d0 <= x["entry_ts"] < d1]
    closed = [x for x in trades if x["status"] == "CLOSED" and x["exit_ts"] and d0 <= x["exit_ts"] < d1]
    cancelled = [x for x in trades if x["status"] == "CANCELLED" and x["exit_ts"] and d0 <= x["exit_ts"] < d1]
    eod_u = []
    for x in (dict(t) for t in trades if open_at(d1, t)):
        lc = last_close(x["nsecode"], d1)
        x["ltp"] = lc
        x["upnl"] = round((lc - x["entry_px"]) * x["qty"], 2) if lc is not None else None
        eod_u.append(x)

    done = [x for x in trades if x["status"] == "CLOSED" and x["exit_ts"] and x["exit_ts"] < d1]
    wins = [x for x in done if (x["pnl"] or 0) > 0]
    overall = {
        "closed_trades": len(done),
        "wins": len(wins),
        "losses": len(done) - len(wins),
        "win_rate": round(len(wins) / len(done) * 100, 1) if done else None,
        "realised_pnl": round(sum(x["pnl"] or 0 for x in done), 2),
        "day_pnl": round(sum(x["pnl"] or 0 for x in closed), 2),
        "open_trades": len(eod_u),
        "unrealised_pnl": round(sum(x["upnl"] or 0 for x in eod_u), 2),
    }
    dec = db.q("SELECT * FROM sm_decision WHERE session_id=%s AND ts >= %s AND ts < %s ORDER BY ts, nsecode",
               (sid, d0, d1))
    cost = db.q1("SELECT COALESCE(SUM(cost_usd),0) AS c, COUNT(*) AS n FROM sm_decision WHERE session_id=%s "
                 "AND ts >= %s AND ts < %s", (sid, d0, d1))
    an = db.q("SELECT nsecode, ts, data FROM sm_analysis WHERE session_id=%s AND trade_date=%s ORDER BY nsecode",
              (sid, d))
    for a in an:
        a["data"] = json.loads(a["data"])
    return {"date": d, "bod": bod, "new": new, "closed": closed, "cancelled": cancelled, "eod": eod_u,
            "overall": overall, "decisions": dec, "cost": cost, "analysis": an}
