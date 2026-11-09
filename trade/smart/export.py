"""smart - export the last N months of a stock (hourly OHLCV + auto analysis) as one text for any AI chat."""
import json
from datetime import datetime

import pandas as pd

import analysis
import config
import db

WARMUP_BARS = 120   # extra candles before the period so SMA50 / slope / RSI are ready on day one

QUESTION = """You are an experienced intraday / swing trader of NSE cash equities.
Below is {months} month(s) of HOURLY data for {sym} ({first} to {last}, {n} candles), with SMA50 and RSI(14) on
hourly closes, a daily auto-analysis line, the latest full analysis, my support / resistance levels and my notes.
I trade the CASH segment, LONG (buy) only, on hourly candles.

Please:
1. Say whether {sym} is GOOD or NOT GOOD for 1-hour trading, and why (hourly range / volatility, volume,
   trend vs. sideways behaviour, gaps, how cleanly it respects SMA50 and RSI levels).
2. Simulate on this data the patterns that could work, for example: hourly close crossing above SMA50,
   pullback to a rising SMA50, RSI moving up through 50, breakout above the previous day high / a resistance,
   bounce from support. For each pattern list the trades it would have taken (date-time, entry, stop loss,
   exit, result), the number of trades, win rate, average gain / loss and total %.
3. Tell me which pattern works best for this stock, with exact rules (entry, stop loss, target / exit,
   when NOT to trade) that I can paste into my 1-hour strategy.
4. Give the current view: is there a setup now, and at what levels.
Keep the answer clear and use tables for the simulation results.
"""


def build(sym, months=3):
    months = max(1, min(int(months), 12))
    all_bars = db.candles(sym, limit=100000)
    if not all_bars:
        return None
    df = analysis.frame(all_bars)
    end = df["ts"].iloc[-1]
    start = (end - pd.DateOffset(months=months)).normalize()
    period = df[df["ts"] >= start]
    if period.empty:
        return None

    lines = [QUESTION.format(months=months, sym=sym, first=f"{period['ts'].iloc[0]:%d-%b-%Y}",
                             last=f"{end:%d-%b-%Y %H:%M}", n=len(period)), ""]

    # hourly candles
    lines.append(f"=== HOURLY CANDLES ({sym}, candle start time IST) ===")
    lines.append("time,open,high,low,close,volume,sma50,rsi14")
    for r in period.itertuples():
        sma = "" if pd.isna(r.sma) else f"{r.sma:.2f}"
        rs = "" if pd.isna(r.rsi) else f"{r.rsi:.1f}"
        vol = "" if pd.isna(r.vol) else int(r.vol)
        lines.append(f"{r.ts:%Y-%m-%d %H:%M},{r.opn:.2f},{r.hgh:.2f},{r.low:.2f},{r.cls:.2f},{vol},{sma},{rs}")
    lines.append("")

    # daily auto analysis (at the last candle of each day, using only data up to then)
    lines.append("=== DAILY AUTO ANALYSIS (at each day's last hourly candle) ===")
    lines.append("date,close,day_chg%,sma50,close_vs_sma50%,sma50_cross,sma50_slope_10d(%/day),rsi_now,rsi_10h")
    last_idx = period.groupby(period["ts"].dt.date).tail(1).index
    for i in last_idx:
        lo = max(0, df.index.get_loc(i) + 1 - config.LOAD_BARS)
        a = analysis.analyse(all_bars[lo:df.index.get_loc(i) + 1])
        s, sl, rs = a["sma50"], a["slope"], a["rsi"]
        lines.append(",".join("" if x is None else str(x) for x in [
            a["day"]["date"], a["close"], a["day"].get("chg_pct", ""), s.get("value", ""), s.get("dist_pct", ""),
            s.get("msg", "").replace(",", ";"), f"{sl.get('msg', '')} {sl.get('pct_per_day', '')}".strip(),
            rs.get("now", ""), (rs.get("msg", "") or "").replace(",", ";")]))
    lines.append("")

    # latest full analysis
    latest = analysis.analyse(all_bars[-config.LOAD_BARS:])
    lines.append("=== LATEST AUTO ANALYSIS (last candle) ===")
    lines.append(json.dumps({k: latest[k] for k in ("ts", "close", "day", "sma50", "slope", "rsi")}, indent=1))
    lines.append("")

    lv = db.levels(sym)
    lines.append("=== MY SUPPORT / RESISTANCE ===")
    lines += [f"{'Support' if l['kind'] == 'S' else 'Resistance'} {l['price']}" + (f" - {l['note']}" if l["note"] else "")
              for l in lv] or ["none set"]
    lines.append("")
    lines.append("=== MY NOTES ===")
    lines.append((db.stock(sym).get("my_analysis") or "none").strip())
    lines.append("")
    lines.append(f"(exported by smart on {datetime.now():%d-%b-%Y %H:%M}; data source tblcm_min src {config.SRC}, "
                 f"tf {config.TF})")
    text = "\n".join(lines)
    fname = f"{sym}_hourly_{months}m_{end:%Y%m%d}.txt"
    return text, fname, len(period)
