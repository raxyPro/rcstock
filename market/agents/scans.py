"""Deal scanners - evaluated "as of" a date and stored in scan_result.

    market scans                       latest trading day
    market scans --date 2026-09-10     any past day (bars rebuilt from data up to that day only)
    market scans --from 2026-09-01 --to 2026-10-16
    market scans --only 1,3            only some priorities

As-of rule: for scan date D every bar is built from daily data <= D. The weekly / monthly bar that
contains D is the *running* bar as it looked on D (later days of that week / month are not used),
so a past scan shows exactly what you would have seen that evening.

Each scan is one small function below - change a threshold there and re-run.
"""
import json
import logging
import time
from datetime import date, datetime

import numpy as np
import pandas as pd

from agents.bars import _period_start
from analytics.indicators import rsi, sma
from db import conn as db

log = logging.getLogger("scans")

# code, priority, timeframe, name, description
SCANS = [
    ("HIGH_3M", 1, "D", "3-month high", "Day's high above the highest high of the previous 63 sessions"),
    ("HIGH_6M", 1, "D", "6-month high", "Day's high above the highest high of the previous 126 sessions"),
    ("HIGH_12M", 1, "D", "12-month high", "Day's high above the highest high of the previous 252 sessions"),
    ("HIGH_ALL", 1, "D", "All-time high", "Day's high above every stored high (data from 2018; needs 1 year of history)"),
    ("SMA50_SUPPORT_D", 2, "D", "50 SMA support, daily", "Low touches the 50 SMA (within 0.5%), body stays above it, lower shadow >= body"),
    ("SMA50_SUPPORT_W", 2, "W", "50 SMA support, weekly", "Running weekly bar: low touches the weekly 50 SMA, body above it, lower shadow >= body"),
    ("SMA50_SUPPORT_M", 2, "M", "50 SMA support, monthly", "Running monthly bar: low touches the monthly 50 SMA, body above it, lower shadow >= body"),
    ("RSI_GFS", 3, None, "RSI grandfather-father-son",
     "Monthly and weekly RSI > 60 on the last completed month and week; daily RSI crossed up through 40 in the last 5 sessions and is still above 40"),
    ("SMA50_ALIGN", 4, None, "50 SMA alignment", "Monthly and weekly close above their 50 SMA, daily close crosses above the daily 50 SMA"),
    ("SMA50_CROSS_D", 5, "D", "50 SMA cross, daily", "Daily close crosses from below to above the daily 50 SMA"),
    ("SMA50_CROSS_W", 5, "W", "50 SMA cross, weekly", "Weekly close crosses from below to above the weekly 50 SMA"),
    ("SMA50_CROSS_M", 5, "M", "50 SMA cross, monthly", "Monthly close crosses from below to above the monthly 50 SMA"),
    ("LONG_LOWER_D", 6, "D", "Long lower shadow, daily", "Lower shadow >= 2x body and >= 60% of the day's range"),
    ("LONG_LOWER_W", 6, "W", "Long lower shadow, weekly", "Running weekly bar: lower shadow >= 2x body and >= 60% of its range"),
    ("LONG_LOWER_M", 6, "M", "Long lower shadow, monthly", "Running monthly bar: lower shadow >= 2x body and >= 60% of its range"),
]
PRIORITY_NAMES = {1: "New highs", 2: "50 SMA support", 3: "RSI grandfather-father-son",
                  4: "50 SMA alignment", 5: "50 SMA cross", 6: "Long lower shadow"}
HIGH_LOOKBACK = {"HIGH_3M": 63, "HIGH_6M": 126, "HIGH_12M": 252}
SUPPORT_TOL = 0.005
GFS_TREND_RSI = 60        # grandfather (monthly) and father (weekly) RSI must be above this
GFS_DAILY_LEVEL = 40      # son: daily RSI crosses up through this level ...
GFS_CROSS_WINDOW = 5      # ... within the last N sessions (including the scan day) and stays above it


# ------------------------------------------------------------------ bar rules (j = bar index)
def sma50_support(b, j):
    s = b["sma50"][j]
    if np.isnan(s):
        return None
    o, h, l, c = b["open"][j], b["high"][j], b["low"][j], b["close"][j]
    body_low, body = min(o, c), abs(c - o)
    lower = body_low - l
    if l <= s * (1 + SUPPORT_TOL) and body_low > s and lower >= body and lower > 0:
        return {"sma50": round(s, 2), "low": round(l, 2), "low_vs_sma_pct": round((l / s - 1) * 100, 2)}
    return None


def sma50_cross_up(b, j):
    if j < 1:
        return None
    s0, s1 = b["sma50"][j - 1], b["sma50"][j]
    if np.isnan(s0) or np.isnan(s1):
        return None
    if b["close"][j - 1] <= s0 and b["close"][j] > s1:
        return {"sma50": round(s1, 2), "close_vs_sma_pct": round((b["close"][j] / s1 - 1) * 100, 2)}
    return None


def long_lower_shadow(b, j):
    o, h, l, c = b["open"][j], b["high"][j], b["low"][j], b["close"][j]
    rng = h - l
    if rng <= 0:
        return None
    body, lower = abs(c - o), min(o, c) - l
    if lower >= 2 * body and lower >= 0.6 * rng:
        return {"lower_shadow_pct_of_range": round(lower / rng * 100, 1)}
    return None


def above_sma50(b, j):
    s = b["sma50"][j]
    return (not np.isnan(s)) and b["close"][j] > s


def rsi_cross_up(b, j, level):
    if j < 1 or np.isnan(b["rsi14"][j - 1]) or np.isnan(b["rsi14"][j]):
        return False
    return b["rsi14"][j - 1] <= level < b["rsi14"][j]


def bar_complete(t, next_day, tf):
    """Is the week / month containing trading day t finished as of t?"""
    if next_day is not None:                                     # past day: is the next session in a new period?
        if tf == "W":
            return next_day.isocalendar()[:2] != t.isocalendar()[:2]
        return (next_day.year, next_day.month) != (t.year, t.month)
    if tf == "W":                                                # latest day: calendar check
        return t.weekday() >= 4
    return t >= (pd.Timestamp(t) + pd.offsets.BMonthEnd(0)).date()


def gfs(D, i, W, M, t, next_day):
    """RSI grandfather-father-son. Returns metrics or None."""
    jm = len(M["rsi14"]) - (1 if bar_complete(t, next_day, "M") else 2)
    jw = len(W["rsi14"]) - (1 if bar_complete(t, next_day, "W") else 2)
    if jm < 0 or jw < 0:
        return None
    rm, rw = M["rsi14"][jm], W["rsi14"][jw]
    if np.isnan(rm) or np.isnan(rw) or rm <= GFS_TREND_RSI or rw <= GFS_TREND_RSI:
        return None
    r = D["rsi14"]
    if np.isnan(r[i]) or r[i] <= GFS_DAILY_LEVEL:
        return None
    for k in range(i, max(i - GFS_CROSS_WINDOW, 0), -1):        # most recent cross in the window
        if not np.isnan(r[k - 1]) and r[k - 1] <= GFS_DAILY_LEVEL < r[k]:
            return {"rsi_m": round(rm, 1), "rsi_w": round(rw, 1), "rsi_d_prev": round(r[k - 1], 1),
                    "rsi_d_cross": round(r[k], 1), "rsi_d": round(r[i], 1), "sessions_ago": i - k}
    return None


# ------------------------------------------------------------------ bars as of a date
def _arrays(df):
    return {k: df[k].to_numpy(dtype=float) for k in ("open", "high", "low", "close", "sma50", "rsi14")}


def asof_bars(daily_upto, tf):
    """Weekly / monthly bars from daily rows up to the scan date (last bar = running bar)."""
    df = daily_upto
    k = _period_start(df["trade_date"], tf).values
    g = df.assign(k=k).groupby("k", sort=True)
    b = pd.DataFrame({"open": g["open"].first(), "high": g["high"].max(), "low": g["low"].min(),
                      "close": g["close"].last()}).reset_index(drop=True)
    b["sma50"] = sma(b["close"], 50)
    b["rsi14"] = rsi(b["close"], 14)
    return _arrays(b)


def evaluate_security(daily, dates, only=None):
    """daily: one security's full history (sorted). Returns list of (date, code, metrics)."""
    d = daily.reset_index(drop=True)
    d["sma50"] = sma(d["close"], 50)
    d["rsi14"] = rsi(d["close"], 14)
    vol = d["volume"].astype(float)
    avg20 = vol.shift(1).rolling(20, min_periods=10).mean()
    D = _arrays(d)
    pos = {t: i for i, t in enumerate(d["trade_date"])}
    want = lambda p: only is None or p in only
    out = []
    for t in dates:
        i = pos.get(t)
        if i is None or i < 1:
            continue
        base = {"close": D["close"][i], "chg_pct": (D["close"][i] / D["close"][i - 1] - 1) * 100,
                "vol_ratio": (vol[i] / avg20[i]) if avg20[i] and not np.isnan(avg20[i]) else None,
                "rsi_d": None if np.isnan(D["rsi14"][i]) else D["rsi14"][i]}
        hits = []
        # P1 new highs
        if want(1):
            h = D["high"]
            for code, n in HIGH_LOOKBACK.items():
                if i >= n and h[i] > h[i - n:i].max():
                    hits.append((code, {"prev_high": round(float(h[i - n:i].max()), 2)}))
            if i >= 252 and h[i] > h[:i].max():
                hits.append(("HIGH_ALL", {"prev_high": round(float(h[:i].max()), 2), "since": str(d["trade_date"][0])}))
        need_wm = any(want(p) for p in (2, 3, 4, 5, 6))
        if need_wm:
            upto = d.iloc[: i + 1]
            W, M = asof_bars(upto, "W"), asof_bars(upto, "M")
            jw, jm = len(W["close"]) - 1, len(M["close"]) - 1
        frames = {"D": (D, i), "W": (W, jw), "M": (M, jm)} if need_wm else {"D": (D, i)}
        for tf, (b, j) in frames.items():
            if want(2):
                r = sma50_support(b, j)
                if r: hits.append((f"SMA50_SUPPORT_{tf}", r))
            if want(5):
                r = sma50_cross_up(b, j)
                if r: hits.append((f"SMA50_CROSS_{tf}", r))
            if want(6):
                r = long_lower_shadow(b, j)
                if r: hits.append((f"LONG_LOWER_{tf}", r))
        if need_wm and want(3):
            r = gfs(D, i, W, M, t, d["trade_date"][i + 1] if i + 1 < len(d) else None)
            if r:
                hits.append(("RSI_GFS", r))
        if need_wm and want(4):
            if above_sma50(M, jm) and above_sma50(W, jw) and sma50_cross_up(D, i):
                hits.append(("SMA50_ALIGN", {"m_close_vs_sma": round((M["close"][jm] / M["sma50"][jm] - 1) * 100, 1),
                                             "w_close_vs_sma": round((W["close"][jw] / W["sma50"][jw] - 1) * 100, 1),
                                             "d_sma50": round(D["sma50"][i], 2)}))
        for code, metrics in hits:
            out.append((t, code, base, metrics))
    return out


# ------------------------------------------------------------------ run + store
def _dates(day=None, start=None, end=None):
    if start or end:
        rows = db.query_df("SELECT DISTINCT trade_date FROM price_daily WHERE trade_date BETWEEN %s AND %s ORDER BY 1",
                           (start or "1900-01-01", end or "2999-12-31"))
    else:
        rows = db.query_df("SELECT MAX(trade_date) AS trade_date FROM price_daily WHERE trade_date <= %s",
                           (day or "2999-12-31",))
    return [pd.Timestamp(x).date() for x in rows["trade_date"].dropna()]


def _store_definitions(cur):
    db.upsert(cur, "scan_definition", ["scan_code", "priority", "timeframe", "name", "description", "sort_order"],
              [(c, p, tf, n, desc, i) for i, (c, p, tf, n, desc) in enumerate(SCANS)])


def run(day=None, start=None, end=None, only=None, batch=60):
    db.init_schema()                                # make sure scan tables exist
    dates = _dates(day, start, end)
    if not dates:
        log.error("no trading days found for the requested date(s)")
        return 0
    only = set(only) if only else None
    t0 = time.time()
    secs = db.query_df("SELECT DISTINCT u.security_id FROM v_universe u WHERE u.sec_type='EQ' ORDER BY 1")["security_id"].tolist()
    log.info("scanning %d stocks for %d day(s) %s..%s%s", len(secs), len(dates), dates[0], dates[-1],
             f" (priorities {sorted(only)})" if only else "")
    rows, last = [], max(dates)
    for k in range(0, len(secs), batch):
        chunk = [int(x) for x in secs[k:k + batch]]
        marks = ",".join(["%s"] * len(chunk))
        daily = db.query_df(f"""SELECT security_id, trade_date, open, high, low, close, volume FROM price_daily
                                WHERE security_id IN ({marks}) AND trade_date <= %s ORDER BY security_id, trade_date""",
                            tuple(chunk) + (last,))
        daily["trade_date"] = pd.to_datetime(daily["trade_date"]).dt.date
        for c in ("open", "high", "low", "close"):
            daily[c] = daily[c].astype(float)
        for sid, d in daily.groupby("security_id"):
            for t, code, base, metrics in evaluate_security(d, dates, only):
                rows.append((t, code, int(sid), round(base["close"], 4), round(base["chg_pct"], 3),
                             None if base["vol_ratio"] is None else round(float(base["vol_ratio"]), 2),
                             None if base["rsi_d"] is None else round(float(base["rsi_d"]), 3),
                             json.dumps(metrics)))
        if len(dates) > 1 or k % (batch * 4) == 0:
            log.info("  %d/%d stocks", min(k + batch, len(secs)), len(secs))
    codes = [c for c, p, *_ in SCANS if only is None or p in only]
    with db.cursor() as cur:
        _store_definitions(cur)
        marks = ",".join(["%s"] * len(codes))
        for t in dates:
            cur.execute(f"DELETE FROM scan_result WHERE scan_date=%s AND scan_code IN ({marks})", (t, *codes))
        db.upsert(cur, "scan_result", ["scan_date", "scan_code", "security_id", "close", "chg_pct", "vol_ratio",
                                       "rsi_d", "details"], rows)
        secs_n = len(secs)
        el = round(time.time() - t0, 1)
        for t in dates:
            n = sum(1 for r in rows if r[0] == t)
            db.upsert(cur, "scan_run", ["scan_date", "run_at", "securities", "hits", "seconds"],
                      [(t, datetime.now().replace(microsecond=0), secs_n, n, el)])
    by_code = {}
    for r in rows:
        by_code[r[1]] = by_code.get(r[1], 0) + 1
    for c, p, tf, n, _ in SCANS:
        if c in codes:
            log.info("  P%d %-26s %4d hits", p, n, by_code.get(c, 0))
    log.info("stored %d hits for %d day(s) in %.0fs", len(rows), len(dates), time.time() - t0)
    return len(rows)
