"""Bars, indicators and candlestick patterns for daily, weekly and monthly timeframes.

  D daily  : price_daily        -> indicator_daily   SMA 20/50/100/200, RSI 14
  W weekly : price_weekly (Mon) -> indicator_weekly  SMA 20/50/100,     RSI 14
  M monthly: price_monthly (1st)-> indicator_monthly SMA 20/50,         RSI 14
  all three -> candle_pattern (19 major patterns, see analytics/candles.py)

The running week / month is included and flagged is_partial=1; its indicators and patterns
are provisional until the bar completes.

Incremental: indicators are always computed on the full history, but only the last
TAIL_DAYS of rows are rewritten - unless the stock's history was re-downloaded since the
last build (split / bonus), it is new, or --full is given; then all its rows are rewritten.
"""
import logging
from datetime import date, datetime, timedelta

import pandas as pd

from agents.prices import last_complete_day
from analytics import candles
from analytics.indicators import rsi, sma
from db import conn as db

log = logging.getLogger("bars")
TAIL_DAYS = 70
FULL = date(1900, 1, 1)

TF = {
    "D": {"name": "daily",   "bars": None,            "key": "trade_date",  "ind": "indicator_daily",
          "smas": (20, 50, 100, 200)},
    "W": {"name": "weekly",  "bars": "price_weekly",  "key": "week_start",  "ind": "indicator_weekly",
          "smas": (20, 50, 100)},
    "M": {"name": "monthly", "bars": "price_monthly", "key": "month_start", "ind": "indicator_monthly",
          "smas": (20, 50)},
}
BY_NAME = {v["name"]: k for k, v in TF.items()}


# ------------------------------------------------------------------ aggregation
def _period_start(dates, tf):
    d = pd.to_datetime(pd.Series(dates))
    if tf == "M":
        return d.dt.to_period("M").dt.start_time.dt.date
    return (d - pd.to_timedelta(d.dt.weekday, unit="D")).dt.date


def _partial_key(tf):
    """Start date of the bar still running, or None if the latest bar is complete."""
    lcd = last_complete_day()
    if tf == "W":
        return lcd - timedelta(days=lcd.weekday()) if lcd.weekday() < 4 else None   # Friday stored => week done
    month_end = (pd.Timestamp(lcd) + pd.offsets.MonthEnd(0)).date()
    return lcd.replace(day=1) if lcd < month_end else None


def make_bars(daily, tf):
    """daily: one security (trade_date, open, high, low, close, volume) -> bars with column `bar`."""
    df = daily.sort_values("trade_date").reset_index(drop=True)
    if tf == "D":
        out = df.rename(columns={"trade_date": "bar"})
        out["is_partial"] = 0
        return out
    df["k"] = _period_start(df["trade_date"], tf).values
    g = df.groupby("k", sort=True)
    b = pd.DataFrame({
        "open": g["open"].first(), "high": g["high"].max(), "low": g["low"].min(),
        "close": g["close"].last(), "volume": g["volume"].sum(),
        "trade_days": g["close"].count(), "last_trade_date": g["trade_date"].last(),
    })
    b.index.name = "bar"
    b = b.reset_index()
    pk = _partial_key(tf)
    b["is_partial"] = (b["bar"] == pk).astype(int) if pk else 0
    return b


def add_indicators(b, tf):
    for n in TF[tf]["smas"]:
        b[f"sma{n}"] = sma(b["close"], n)
    b["rsi14"] = rsi(b["close"], 14)
    return b


# ------------------------------------------------------------------ build
def _states():
    bs = db.query_df("SELECT security_id, timeframe, built_at, last_bar FROM build_state")
    built = {(int(r.security_id), r.timeframe): (r.built_at, r.last_bar) for r in bs.itertuples(index=False)}
    ss = db.query_df("SELECT security_id, MAX(last_full_sync) AS lfs FROM sync_state GROUP BY security_id")
    resync = {int(r.security_id): r.lfs for r in ss.itertuples(index=False) if pd.notna(r.lfs)}
    return built, resync


def _cutoff(sid, tf, built, resync, full):
    st = built.get((sid, tf))
    if full or st is None or st[1] is None:
        return FULL
    built_at, last_bar = st
    lfs = resync.get(sid)
    if lfs is not None and pd.Timestamp(lfs) > pd.Timestamp(built_at):
        return FULL                                   # history re-downloaded since last build
    return pd.Timestamp(last_bar).date() - timedelta(days=TAIL_DAYS)


def _f(v, nd):
    return None if pd.isna(v) else round(float(v), nd)


def build(timeframes=("D", "W", "M"), full=False, batch=50):
    tfs = [BY_NAME.get(t, t) for t in timeframes]
    ids = db.query_df("SELECT DISTINCT security_id FROM price_daily ORDER BY security_id")["security_id"].tolist()
    built, resync = _states()
    stats = {tf: {"securities": 0, "full": 0, "rows": 0, "patterns": 0} for tf in tfs}
    for i in range(0, len(ids), batch):
        chunk = [int(x) for x in ids[i:i + batch]]
        marks = ",".join(["%s"] * len(chunk))
        daily = db.query_df(f"""SELECT security_id, trade_date, open, high, low, close, volume
                                FROM price_daily WHERE security_id IN ({marks})""", tuple(chunk))
        for c in ("open", "high", "low", "close"):
            daily[c] = daily[c].astype(float)
        daily["volume"] = daily["volume"].astype("int64")
        now = datetime.now().replace(microsecond=0)
        for tf in tfs:
            cfg = TF[tf]
            cut_rows, bar_rows, ind_rows, pat_rows, state_rows = [], [], [], [], []
            for sid, d in daily.groupby("security_id"):
                sid = int(sid)
                b = add_indicators(make_bars(d, tf), tf)
                pats = candles.detect(b)
                cut = _cutoff(sid, tf, built, resync, full)
                keep = b["bar"] >= cut
                for r in b[keep].itertuples(index=False):
                    if cfg["bars"]:
                        bar_rows.append((sid, r.bar, r.open, r.high, r.low, r.close, int(r.volume), int(r.trade_days),
                                         r.last_trade_date, int(r.is_partial)))
                    ind_rows.append((sid, r.bar) + tuple(_f(getattr(r, f"sma{n}"), 4) for n in cfg["smas"])
                                    + (_f(r.rsi14, 3),))
                if len(pats):
                    pats["bar"] = b["bar"].iloc[pats["pos"]].values
                    for p in pats[pats["bar"] >= cut].itertuples(index=False):
                        pat_rows.append((sid, tf, p.bar, p.pattern, p.direction))
                cut_rows.append((sid, cut))
                state_rows.append((sid, tf, now, b["bar"].iloc[-1]))
                st = stats[tf]
                st["securities"] += 1
                st["full"] += int(cut == FULL)
            with db.cursor() as cur:
                if cfg["bars"]:
                    cur.executemany(f"DELETE FROM {cfg['bars']} WHERE security_id=%s AND {cfg['key']}>=%s", cut_rows)
                    db.upsert(cur, cfg["bars"], ["security_id", cfg["key"], "open", "high", "low", "close", "volume",
                                                 "trade_days", "last_trade_date", "is_partial"], bar_rows)
                cur.executemany(f"DELETE FROM {cfg['ind']} WHERE security_id=%s AND {cfg['key']}>=%s", cut_rows)
                db.upsert(cur, cfg["ind"], ["security_id", cfg["key"]] + [f"sma{n}" for n in cfg["smas"]] + ["rsi14"],
                          ind_rows)
                cur.executemany("DELETE FROM candle_pattern WHERE security_id=%s AND timeframe=%s AND bar_date>=%s",
                                [(s, tf, c) for s, c in cut_rows])
                db.upsert(cur, "candle_pattern", ["security_id", "timeframe", "bar_date", "pattern", "direction"],
                          pat_rows)
                db.upsert(cur, "build_state", ["security_id", "timeframe", "built_at", "last_bar"], state_rows)
            stats[tf]["rows"] += len(ind_rows)
            stats[tf]["patterns"] += len(pat_rows)
    for tf in tfs:
        s = stats[tf]
        log.info("%-7s %d securities (%d full rebuild), %d indicator rows written, %d patterns",
                 TF[tf]["name"], s["securities"], s["full"], s["rows"], s["patterns"])
    return stats
