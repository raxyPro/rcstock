# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------
"""
Nifty candle / 50-SMA crossover backtest on any timeframe (always in the market).

  Timeframes (--tf): 5m, 15m (default), 30m, 1h, 4h, 1d

  Bullish cross (close moves from <= SMA50 to > SMA50): at that candle's close,
      close any short and go LONG  qty (default 65).
  Bearish cross (close moves from >= SMA50 to < SMA50): at that candle's close,
      close any long and go SHORT qty.
  The open position at the end is marked to the last close.

  Optional RSI filter (--rsi [N], default N=14, level --rsi-level 50):
      a cross still closes the opposite position, but a new LONG is opened only
      if RSI > level and a new SHORT only if RSI < level; otherwise it stays flat
      until the next cross.

Data: ICICI Breeze NIFTY index candles. Intraday timeframes are built from
5-minute candles, anchored to 09:15 each day (1h = 09:15-10:15 ..., 4h =
09:15-13:15 and 13:15-15:30); 1d uses Breeze daily candles.
Logs in through libs/ic/ic_key.py; if the
daily token has expired, run:  runag ic-token <today's apisession token>
Candles are cached in output/backtest/ so re-runs with other settings are instant.

    runag bt-sma15                               15m candles from 01-Jul-2026 to today
    runag bt-sma15 --tf 1h                       hourly candles (5m 15m 30m 1h 4h 1d)
    runag bt-sma15 --tf 1d --start 2025-01-01 --sma 20
    runag bt-sma15 01-Aug-26                     start date without the flag
    runag bt-sma15 01-Aug-26 30-Sep-26 --tf 1h   start and end date
    (dates: 2026-08-01, 01-08-2026, 01-Aug-26 or 01-Aug-2026)
    runag bt-sma15 --start 2026-08-01 --qty 130
    runag bt-sma15 --cost 40                     Rs per order (brokerage + taxes) deducted
    runag bt-sma15 --rsi                         only long if RSI(14) > 50, only short if RSI(14) < 50
    runag bt-sma15 --rsi 9 --rsi-level 55
    runag bt-sma15 --refresh                     ignore the cache and download again
"""
import argparse
import html
import time
import webbrowser
from datetime import datetime, timedelta

import pandas as pd

OUT = agent_env.OUTPUT_DIR / "backtest"
# timeframe -> (minutes per candle, Breeze interval to download); 1d uses daily candles
TIMEFRAMES = {"5m": (5, "5minute"), "15m": (15, "5minute"), "30m": (30, "5minute"),
              "1h": (60, "5minute"), "4h": (240, "5minute"), "1d": (None, "1day")}
LABEL = {"5m": "5-minute", "15m": "15-minute", "30m": "30-minute", "1h": "1-hour", "4h": "4-hour", "1d": "daily"}
SESSION_MIN = 375          # 09:15-15:30


def bars_per_day(tf):
    m = TIMEFRAMES[tf][0]
    return 1 if m is None else -(-SESSION_MIN // m)


def warmup_days(tf, sma):
    """Calendar days of extra history so the SMA is ready on the start date (with margin for holidays)."""
    trading_days = -(-sma // bars_per_day(tf)) + 2
    return int(trading_days * 7 / 5 * 1.25) + 5


# ---------------------------------------------------------------- data
def breeze(account="icRax"):
    """Breeze session from libs/ic/ic_key.py (token in ic.config, refreshed with runag ic-token)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("ic_key", agent_env.LIBS_DIR / "ic" / "ic_key.py")
    ic_key = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ic_key)
    try:
        return ic_key.getBreezeKey(account)
    except PermissionError as e:            # ic.config token is from an earlier day
        raise SystemExit(f"ICICI Breeze session has expired.\n  {e}\n"
                         "  Refresh it with:  runag ic-token <today's apisession token>")
    except Exception as e:
        raise SystemExit(f"Breeze login failed: {e}\n  Try:  runag ic-token <today's apisession token>")


def download(b, interval, start, end):
    """Breeze returns at most ~1000 candles per call, so fetch in chunks."""
    step = 9 if interval == "5minute" else 365
    frames, d = [], start
    while d <= end:
        e = min(d + timedelta(days=step), end)
        r = b.get_historical_data_v2(
            interval=interval, stock_code="NIFTY", exchange_code="NSE", product_type="cash",
            from_date=f"{d:%Y-%m-%d}T09:00:00.000Z", to_date=f"{e:%Y-%m-%d}T15:35:00.000Z")
        rows = (r or {}).get("Success") or []
        if not rows and (r or {}).get("Error"):
            raise SystemExit(f"Breeze error for {d:%d-%b} to {e:%d-%b}: {r['Error']}")
        print(f"  {d:%d-%b-%Y} .. {e:%d-%b-%Y}: {len(rows)} candles")
        frames.append(pd.DataFrame(rows))
        d = e + timedelta(days=1)
        time.sleep(0.3)
    df = pd.concat(frames, ignore_index=True)
    if df.empty:
        raise SystemExit("Breeze returned no candles")
    df["datetime"] = pd.to_datetime(df["datetime"])
    for c in ("open", "high", "low", "close"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df[["datetime", "open", "high", "low", "close"]].drop_duplicates("datetime").sort_values("datetime")


def resample(df, tf):
    """Combine 5-minute candles into tf candles anchored at 09:15 each day (no overnight bleed)."""
    if tf == "1d":
        d = df.copy()
        d["datetime"] = d["datetime"].dt.normalize()
        return d.drop_duplicates("datetime", keep="last").reset_index(drop=True)
    minutes = TIMEFRAMES[tf][0]
    d = df.set_index("datetime").between_time("09:15", "15:29").reset_index()
    day = d["datetime"].dt.normalize()
    since_open = (d["datetime"] - day - pd.Timedelta(hours=9, minutes=15)).dt.total_seconds() // 60
    d["bar"] = day + pd.Timedelta(hours=9, minutes=15) + pd.to_timedelta((since_open // minutes) * minutes, unit="m")
    out = d.groupby("bar").agg(open=("open", "first"), high=("high", "max"),
                               low=("low", "min"), close=("close", "last")).dropna()
    return out.rename_axis("datetime").reset_index()


def load_candles(start, end, tf, sma, refresh):
    """Download (or reuse) the base candles covering start - warm-up .. end, then resample to tf.
    Any cached file of the same interval that covers the range is reused."""
    OUT.mkdir(parents=True, exist_ok=True)
    interval = TIMEFRAMES[tf][1]
    fetch_from = start - timedelta(days=warmup_days(tf, sma))
    base = "5min" if interval == "5minute" else "1day"
    if not refresh:
        for f in sorted(OUT.glob(f"nifty_{base}_*_*.csv")):
            try:
                f0, f1 = (datetime.strptime(x, "%Y%m%d") for x in f.stem.split("_")[-2:])
            except ValueError:
                continue
            if f0 <= fetch_from and f1 >= end:
                print(f"Using cached candles {f.name}")
                return resample(pd.read_csv(f, parse_dates=["datetime"]), tf)
    cache = OUT / f"nifty_{base}_{fetch_from:%Y%m%d}_{end:%Y%m%d}.csv"
    print(f"Downloading NIFTY {interval} candles {fetch_from:%d-%b-%Y} .. {end:%d-%b-%Y} from Breeze")
    df = download(breeze(), interval, fetch_from, end)
    df.to_csv(cache, index=False)
    return resample(df, tf)


# ---------------------------------------------------------------- strategy
def rsi(close, n):
    """Wilder's RSI."""
    d = close.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    return 100 - 100 / (1 + up / dn.replace(0, float("nan")))


def backtest(c, start, sma_len, qty, cost, rsi_len=None, rsi_level=50.0):
    """Returns (candles, trades, skipped) - skipped = entries blocked by the RSI filter."""
    c = c.copy()
    c["sma"] = c["close"].rolling(sma_len).mean()
    c["rsi"] = rsi(c["close"], rsi_len) if rsi_len else float("nan")
    above = c["close"] > c["sma"]
    prev = above.shift(1)
    c["signal"] = ""
    valid = c["sma"].notna() & c["sma"].shift(1).notna()
    c.loc[valid & above & (prev == False), "signal"] = "BUY"     # noqa: E712
    c.loc[valid & ~above & (prev == True), "signal"] = "SELL"    # noqa: E712
    c = c[c["datetime"] >= pd.Timestamp(start)].reset_index(drop=True)

    trades, pos, skipped = [], None, []
    for r in c.itertuples():
        if not r.signal:
            continue
        side = "LONG" if r.signal == "BUY" else "SHORT"
        if pos and pos["side"] == side:
            continue
        if pos:                                             # a cross always closes the opposite position
            trades.append(close(pos, r.datetime, r.close, qty, cost, "cross"))
            pos = None
        if rsi_len:
            ok = (r.rsi > rsi_level) if side == "LONG" else (r.rsi < rsi_level)
            if not ok:                                      # RSI filter blocks the new entry -> stay flat
                skipped.append({"time": r.datetime, "side": side, "price": r.close, "rsi": r.rsi})
                continue
        pos = {"side": side, "entry_time": r.datetime, "entry": r.close, "rsi": r.rsi}
    if pos and len(c):                                      # mark open position to market
        last = c.iloc[-1]
        trades.append(close(pos, last["datetime"], last["close"], qty, cost, "open (marked)"))
    t = pd.DataFrame(trades)
    if not t.empty:
        t.insert(0, "no", range(1, len(t) + 1))
        t["cum_pnl"] = t["pnl"].cumsum()
    return c, t, pd.DataFrame(skipped)


def close(pos, t, price, qty, cost, how):
    pts = (price - pos["entry"]) if pos["side"] == "LONG" else (pos["entry"] - price)
    orders = 2 if how == "cross" else 1
    gross = pts * qty
    return {"side": pos["side"], "entry_time": pos["entry_time"], "entry": pos["entry"], "entry_rsi": pos["rsi"],
            "exit_time": t, "exit": price, "points": pts, "gross": gross,
            "costs": cost * orders, "pnl": gross - cost * orders, "status": how}


def stats(t, c):
    if t.empty:
        return {}
    eq = t["cum_pnl"]
    dd = (eq - eq.cummax().clip(lower=0)).min()
    wins, losses = t[t["pnl"] > 0], t[t["pnl"] <= 0]
    return {
        "net": t["pnl"].sum(), "gross": t["gross"].sum(), "costs": t["costs"].sum(), "trades": len(t),
        "wins": len(wins), "losses": len(losses), "win_rate": len(wins) / len(t) * 100,
        "avg_win": wins["pnl"].mean() if len(wins) else 0, "avg_loss": losses["pnl"].mean() if len(losses) else 0,
        "best": t["pnl"].max(), "worst": t["pnl"].min(), "max_dd": dd, "points": t["points"].sum(),
        "long_pnl": t.loc[t["side"] == "LONG", "pnl"].sum(), "short_pnl": t.loc[t["side"] == "SHORT", "pnl"].sum(),
        "first": c["datetime"].iloc[0], "last": c["datetime"].iloc[-1],
        "nifty_from": c["close"].iloc[0], "nifty_to": c["close"].iloc[-1],
    }


# ---------------------------------------------------------------- report
def monthly_table(t):
    """Per month (of trade exit): long-only, short-only and total trade counts and P&L."""
    m = t.assign(m=t["exit_time"].dt.strftime("%Y-%m"))
    out = pd.DataFrame(index=sorted(m["m"].unique()))
    for side, key in (("LONG", "long"), ("SHORT", "short")):
        g = m[m["side"] == side].groupby("m")["pnl"]
        out[f"{key}_n"] = g.size()
        out[f"{key}_pnl"] = g.sum()
    out = out.fillna(0)
    out["total_n"] = out["long_n"] + out["short_n"]
    out["total_pnl"] = out["long_pnl"] + out["short_pnl"]
    out["points"] = m.groupby("m")["points"].sum()
    return out


def rs(v):
    return f"{'-' if v < 0 else ''}Rs {abs(v):,.0f}"


def svg_curve(t, w=1100, h=260, pad=40):
    pts = [(t["entry_time"].iloc[0], 0.0)] + list(zip(t["exit_time"], t["cum_pnl"]))
    xs = [p[0].timestamp() for p in pts]
    ys = [p[1] for p in pts]
    x0, x1 = min(xs), max(xs) or 1
    y0, y1 = min(ys + [0]), max(ys + [0])
    span = (y1 - y0) or 1
    X = lambda x: pad + (x - x0) / ((x1 - x0) or 1) * (w - 2 * pad)
    Y = lambda y: h - pad - (y - y0) / span * (h - 2 * pad)
    path = " ".join(f"{'M' if i == 0 else 'L'}{X(x):.1f},{Y(y):.1f}" for i, (x, y) in enumerate(zip(xs, ys)))
    zero = Y(0)
    color = "var(--pos)" if ys[-1] >= 0 else "var(--neg)"
    ticks = "".join(
        f'<text x="{pad - 6}" y="{Y(v) + 4:.1f}" text-anchor="end">{v / 1000:,.0f}k</text>'
        f'<line x1="{pad}" x2="{w - pad}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="grid"/>'
        for v in sorted({y0, 0.0, y1}))
    return (f'<svg viewBox="0 0 {w} {h}" class="curve" role="img" aria-label="Cumulative P&amp;L">'
            f'{ticks}<line x1="{pad}" x2="{w - pad}" y1="{zero:.1f}" y2="{zero:.1f}" class="zero"/>'
            f'<path d="{path}" fill="none" stroke="{color}" stroke-width="2"/>'
            f'<text x="{pad}" y="{h - 10}">{pts[0][0]:%d-%b}</text>'
            f'<text x="{w - pad}" y="{h - 10}" text-anchor="end">{pts[-1][0]:%d-%b}</text></svg>')


def write_html(path, t, s, a, skipped):
    def kpi(label, val, cls=""):
        return f'<div class="kpi {cls}"><span>{label}</span><b>{html.escape(str(val))}</b></div>'
    sign = lambda v: "pos" if v >= 0 else "neg"
    kpis = "".join([
        kpi("Net P&amp;L", rs(s["net"]), sign(s["net"])), kpi("Nifty points", f"{s['points']:+,.1f}", sign(s["points"])),
        kpi("Trades", s["trades"]), kpi("Win rate", f"{s['win_rate']:.0f}%  ({s['wins']}W / {s['losses']}L)"),
        kpi("Avg win / loss", f"{rs(s['avg_win'])} / {rs(s['avg_loss'])}"),
        kpi("Best / worst", f"{rs(s['best'])} / {rs(s['worst'])}"),
        kpi("Max drawdown", rs(s["max_dd"]), "neg" if s["max_dd"] < 0 else ""),
        kpi("Long / short P&amp;L", f"{rs(s['long_pnl'])} / {rs(s['short_pnl'])}"),
        *( [kpi(f"Entries blocked by RSI", f"{len(skipped)}  ({(skipped['side'] == 'LONG').sum() if len(skipped) else 0} long / "
                f"{(skipped['side'] == 'SHORT').sum() if len(skipped) else 0} short)")] if a.rsi else [] ),
    ])
    tfmt = "%d-%b-%y" if a.tf == "1d" else "%d-%b %H:%M"
    rows = "".join(
        f"<tr><td>{r.no}</td><td class='{'pos' if r.side == 'LONG' else 'neg'}'>{r.side}</td>"
        f"<td>{r.entry_time.strftime(tfmt)}</td><td class='n'>{r.entry:,.2f}</td>"
        + (f"<td class='n'>{r.entry_rsi:,.1f}</td>" if a.rsi else "") +
        f"<td>{r.exit_time.strftime(tfmt)}{' *' if r.status != 'cross' else ''}</td><td class='n'>{r.exit:,.2f}</td>"
        f"<td class='n {sign(r.points)}'>{r.points:+,.2f}</td><td class='n {sign(r.pnl)}'>{r.pnl:,.0f}</td>"
        f"<td class='n {sign(r.cum_pnl)}'>{r.cum_pnl:,.0f}</td></tr>"
        for r in t.itertuples())
    monthly = monthly_table(t)
    def mrow(label, r, total=False):
        cells = [f"<td>{'<b>' + label + '</b>' if total else label}</td>"]
        for side in ("long", "short", "total"):
            cells.append(f"<td class='n'>{int(r[side + '_n'])}</td>")
            cells.append(f"<td class='n {sign(r[side + '_pnl'])}'>{r[side + '_pnl']:,.0f}</td>")
        cells.append(f"<td class='n {sign(r['points'])}'>{r['points']:+,.1f}</td>")
        return f"<tr{' class=tot' if total else ''}>{''.join(cells)}</tr>"
    mrows = "".join(mrow(f"{pd.Timestamp(m + '-01'):%b %Y}", r) for m, r in monthly.iterrows()) \
        + mrow("Total", monthly.sum(numeric_only=True), total=True)
    cost_note = f"Costs: Rs {a.cost:,.0f} per order deducted." if a.cost else "No brokerage, taxes or slippage deducted."
    page = f"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Nifty {a.tf} SMA{a.sma} backtest</title><style>
:root{{--bg:#0f1524;--panel:#161e33;--line:#26304d;--text:#e6e9f2;--muted:#8b93ad;--pos:#4cc38a;--neg:#ff7b7b}}
@media (prefers-color-scheme:light){{:root{{--bg:#f6f7fb;--panel:#fff;--line:#e2e5ee;--text:#1c2233;--muted:#6b7389;--pos:#1a8a55;--neg:#c23b3b}}}}
body{{margin:0;background:var(--bg);color:var(--text);font:14px/1.45 system-ui,Segoe UI,sans-serif}}
main{{max-width:1150px;margin:0 auto;padding:24px 16px 48px}} h1{{font-size:20px;margin:0 0 4px}} h2{{font-size:15px;margin:28px 0 8px}}
.sub{{color:var(--muted);font-size:12px}} .kpis{{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:10px;margin:16px 0}}
.kpi{{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:8px 12px}}
.kpi span{{display:block;color:var(--muted);font-size:11px}} .kpi b{{font-size:15px;font-variant-numeric:tabular-nums}}
.kpi.pos b,.pos{{color:var(--pos)}} .kpi.neg b,.neg{{color:var(--neg)}}
.panel{{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:8px;overflow:auto}}
.curve{{width:100%;height:auto;display:block}} .curve text{{fill:var(--muted);font-size:11px}}
.curve .grid{{stroke:var(--line)}} .curve .zero{{stroke:var(--muted);stroke-dasharray:4 4}}
table{{border-collapse:collapse;width:100%;white-space:nowrap}} th,td{{padding:6px 10px;border-bottom:1px solid var(--line);text-align:left}}
th{{font-size:12px;color:var(--muted);position:sticky;top:0;background:var(--panel)}} td.n,th.n{{text-align:right;font-variant-numeric:tabular-nums}}
tr.tot td{{border-top:2px solid var(--muted);font-weight:600}} th.grp{{text-align:center;border-bottom:1px solid var(--line)}}
footer{{margin-top:24px;color:var(--muted);font-size:12px;line-height:1.6}}
</style></head><body><main>
<h1>Nifty {LABEL[a.tf]} SMA{a.sma} crossover</h1>
<div class="sub">{s['first']:%d-%b-%Y %H:%M} to {s['last']:%d-%b-%Y %H:%M} &middot; {LABEL[a.tf]} candles &middot; quantity {a.qty} &middot;{f" RSI({a.rsi}) filter at {a.rsi_level:g} &middot;" if a.rsi else ""}
Nifty {s['nifty_from']:,.2f} &rarr; {s['nifty_to']:,.2f} &middot; generated {datetime.now():%d-%b-%Y %H:%M}</div>
<div class="kpis">{kpis}</div>
<h2>Cumulative P&amp;L (Rs)</h2><div class="panel">{svg_curve(t)}</div>
<h2>By month (P&amp;L in Rs, by the month each trade closed)</h2><div class="panel"><table><thead>
<tr><th rowspan="2">Month</th><th class="n grp" colspan="2">Long only</th><th class="n grp" colspan="2">Short only</th><th class="n grp" colspan="2">Total</th><th class="n" rowspan="2">Nifty points</th></tr>
<tr><th class="n">Trades</th><th class="n">P&amp;L</th><th class="n">Trades</th><th class="n">P&amp;L</th><th class="n">Trades</th><th class="n">P&amp;L</th></tr>
</thead><tbody>{mrows}</tbody></table></div>
<h2>All trades</h2><div class="panel"><table><thead><tr><th>#</th><th>Side</th><th>Entry</th><th class="n">Entry price</th>{'<th class="n">RSI</th>' if a.rsi else ''}
<th>Exit</th><th class="n">Exit price</th><th class="n">Points</th><th class="n">P&amp;L (Rs)</th><th class="n">Cumulative</th></tr></thead>
<tbody>{rows}</tbody></table></div>
<footer>Rules: on a {LABEL[a.tf]} candle that closes above its {a.sma}-period SMA after closing at/below it on the previous candle,
close any short and buy {a.qty} at that candle's close; on the opposite cross, close any long and sell {a.qty}.
{f"RSI filter: RSI({a.rsi}) must be above {a.rsi_level:g} to go long and below {a.rsi_level:g} to go short; "
  "a cross still closes the opposite position, and when the entry is blocked the strategy stays flat until the next cross."
  if a.rsi else "Always in the market after the first signal."} * = position still open, marked at the last close.<br>
Prices are the NIFTY 50 index ({"ICICI Breeze daily candles" if a.tf == "1d" else "ICICI Breeze 5-minute candles combined into " + LABEL[a.tf] + " candles from 09:15"}), not Nifty futures, so
futures premium and monthly rollover are ignored. {cost_note}</footer>
</main></body></html>"""
    path.write_text(page, encoding="utf-8")


# ---------------------------------------------------------------- main
def parse_date(v, label):
    for f in ("%Y-%m-%d", "%d-%m-%Y", "%d-%b-%y", "%d-%b-%Y", "%d/%m/%Y", "%d.%m.%Y"):
        try:
            return datetime.strptime(str(v).strip().title(), f)
        except ValueError:
            pass
    raise SystemExit(f"Can't read {label} date '{v}'. Use e.g. 2026-08-01, 01-08-2026 or 01-Aug-26")


def main():
    p = argparse.ArgumentParser(description="Nifty SMA crossover backtest on 5m/15m/30m/1h/4h/1d candles (Breeze data)")
    p.add_argument("--tf", choices=list(TIMEFRAMES), default="15m", help="Candle timeframe (default 15m)")
    p.add_argument("dates", nargs="*", metavar="START [END]", help="Optional start and end date, e.g. 01-Aug-26 30-Sep-26")
    p.add_argument("--start", help="Backtest start date (default 01-Jul-2026)")
    p.add_argument("--end", help="End date (default today)")
    p.add_argument("--qty", type=int, default=65, help="Quantity per position (default 65 = 1 Nifty lot)")
    p.add_argument("--sma", type=int, default=50, help="SMA period in candles of --tf (default 50)")
    p.add_argument("--rsi", type=int, nargs="?", const=14, default=None, metavar="N",
                   help="RSI filter: long only if RSI(N) > level, short only if RSI(N) < level (N default 14)")
    p.add_argument("--rsi-level", type=float, default=50.0, help="RSI level for the filter (default 50)")
    p.add_argument("--cost", type=float, default=0.0, help="Rs per order for brokerage/taxes (default 0)")
    p.add_argument("--refresh", action="store_true", help="Download candles again instead of using the cache")
    p.add_argument("--no-open", action="store_true", help="Don't open the HTML report")
    a = p.parse_args()
    if len(a.dates) > 2:
        raise SystemExit("Give at most two dates: START [END]")
    pos = a.dates + [None, None]
    start = parse_date(a.start or pos[0] or "2026-07-01", "start")
    end = parse_date(a.end or pos[1], "end") if (a.end or pos[1]) else datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    if end > datetime.now():
        end = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    if start >= end:
        raise SystemExit(f"Start {start:%d-%b-%Y} must be before end {end:%d-%b-%Y}")

    candles = load_candles(start, end, a.tf, a.sma, a.refresh)
    if candles["datetime"].lt(pd.Timestamp(start)).sum() < a.sma:
        print(f"Warning: only {candles['datetime'].lt(pd.Timestamp(start)).sum()} candles before the start date; "
              f"the SMA{a.sma} needs {a.sma}, so early signals start later")
    bars, t, skipped = backtest(candles, start, a.sma, a.qty, a.cost, a.rsi, a.rsi_level)
    if t.empty:
        raise SystemExit("No crossover signals in this period")
    s = stats(t, bars)

    print(f"\nNifty {a.tf} SMA{a.sma} crossover | {s['first']:%d-%b-%Y} to {s['last']:%d-%b-%Y} | qty {a.qty}"
          + (f" | RSI({a.rsi}) filter at {a.rsi_level:g}" if a.rsi else ""))
    print(f"  Net P&L      {rs(s['net'])}   ({s['points']:+,.1f} Nifty points)")
    print(f"  Trades       {s['trades']}  win rate {s['win_rate']:.0f}%  ({s['wins']}W / {s['losses']}L)")
    print(f"  Avg win/loss {rs(s['avg_win'])} / {rs(s['avg_loss'])}   best {rs(s['best'])}  worst {rs(s['worst'])}")
    print(f"  Max drawdown {rs(s['max_dd'])}   long {rs(s['long_pnl'])}  short {rs(s['short_pnl'])}")
    if a.rsi:
        nl = (skipped["side"] == "LONG").sum() if len(skipped) else 0
        print(f"  RSI filter   blocked {len(skipped)} entries ({nl} long, {len(skipped) - nl} short) - flat until next cross")
    show = t[["no", "side", "entry_time", "entry", "exit_time", "exit", "points", "pnl", "cum_pnl"]].tail(10).copy()
    tfmt = "%d-%b-%y" if a.tf == "1d" else "%d-%b %H:%M"
    show["entry_time"] = show["entry_time"].dt.strftime(tfmt)
    show["exit_time"] = show["exit_time"].dt.strftime(tfmt)
    mt = monthly_table(t)
    mt.loc["Total"] = mt.sum(numeric_only=True)
    con = pd.DataFrame({"Long trades": mt["long_n"].astype(int), "Long P&L": mt["long_pnl"],
                        "Short trades": mt["short_n"].astype(int), "Short P&L": mt["short_pnl"],
                        "Total P&L": mt["total_pnl"]})
    con.index = [i if i == "Total" else pd.Timestamp(i + "-01").strftime("%b %Y") for i in con.index]
    print("\nBy month")
    print(con.to_string(float_format=lambda v: f"{v:,.0f}"))
    print("\nLast 10 trades")
    print(show.to_string(index=False, float_format=lambda v: f"{v:,.2f}"))

    OUT.mkdir(parents=True, exist_ok=True)
    tag = f"{a.tf}_sma{a.sma}{f'_rsi{a.rsi}' if a.rsi else ''}_{start:%Y%m%d}_{end:%Y%m%d}"
    t.to_csv(OUT / f"nifty_sma_trades_{tag}.csv", index=False)
    path = OUT / f"nifty_sma_{tag}.html"
    write_html(path, t, s, a, skipped)
    print(f"\nReport: {path}")
    if not a.no_open:
        webbrowser.open(path.resolve().as_uri())


if __name__ == "__main__":
    main()
