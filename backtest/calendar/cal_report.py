"""Writes the backtest output folder: CSVs, summary.txt and report.html."""
from __future__ import annotations

import html
import json
from pathlib import Path

import numpy as np
import pandas as pd


def stats(trades: pd.DataFrame, daily: pd.DataFrame) -> dict:
    if trades.empty:
        return {"trades": 0}
    eq = daily["equity"] if not daily.empty else pd.Series([0.0])
    dd = (eq - eq.cummax()).min()
    win = trades["net_pnl"] > 0
    gw, gl = trades.loc[win, "net_pnl"].sum(), -trades.loc[~win, "net_pnl"].sum()
    return {
        "trades": int(len(trades)),
        "net_pnl": round(trades["net_pnl"].sum(), 2),
        "gross_pnl": round(trades["gross_pnl"].sum(), 2),
        "costs": round(trades["costs"].sum(), 2),
        "win_rate_pct": round(100 * win.mean(), 1),
        "avg_net_pnl": round(trades["net_pnl"].mean(), 2),
        "avg_pnl_pct_debit": round(trades["pnl_pct_debit"].mean(), 2),
        "avg_days": round(trades["days"].mean(), 1),
        "profit_factor": round(gw / gl, 2) if gl > 0 else None,
        "best": round(trades["net_pnl"].max(), 2),
        "worst": round(trades["net_pnl"].min(), 2),
        "max_drawdown": round(float(dd), 2),
    }


def _group(trades: pd.DataFrame, col: str) -> pd.DataFrame:
    if trades.empty:
        return pd.DataFrame()
    g = trades.groupby(col).agg(trades=("net_pnl", "size"), net_pnl=("net_pnl", "sum"),
                                avg_pct=("pnl_pct_debit", "mean"), win_pct=("net_pnl", lambda s: 100 * (s > 0).mean()))
    return g.round(2)


def blockers(cands: pd.DataFrame) -> pd.DataFrame:
    """For each rule: on how many days did it block every candidate of a type?"""
    if cands.empty:
        return pd.DataFrame()
    rows = []
    for t, g in cands.groupby("type"):
        days = g["date"].nunique()
        entered = g.groupby("date")["ok"].any().sum()
        row = {"type": t, "days_checked": days, "days_with_valid_candidate": int(entered)}
        for r in ("r1", "r2", "r3", "r4", "r5", "r6"):
            if r in g:
                row[f"{r}_fail_days"] = int((~g.groupby("date")[r].apply(lambda s: s.fillna(False).astype(bool).any())).sum())
        row["score_below_min_days"] = int(g.groupby("date")["fail"].apply(
            lambda s: s.str.contains("score").all() if len(s) else False).sum())
        rows.append(row)
    return pd.DataFrame(rows)


def liquidity_hint(cands: pd.DataFrame) -> str:
    if cands.empty or "near_oi" not in cands:
        return ""
    q = cands[["near_oi", "far_oi", "near_vol", "far_vol"]].quantile([0.1, 0.5, 0.9]).round(0)
    return "Candidate-leg OI / volume (tblfo units) at the 10th / 50th / 90th percentile:\n" + q.to_string()


def _svg_equity(daily: pd.DataFrame, w=900, h=260) -> str:
    if daily.empty:
        return ""
    y = daily["equity"].astype(float).values
    n = len(y)
    lo, hi = min(0.0, y.min()), max(0.0, y.max())
    span = (hi - lo) or 1.0
    px = lambda i: 50 + (w - 60) * i / max(n - 1, 1)
    py = lambda v: 10 + (h - 40) * (1 - (v - lo) / span)
    pts = " ".join(f"{px(i):.1f},{py(v):.1f}" for i, v in enumerate(y))
    d0, d1 = str(daily["date"].iloc[0]), str(daily["date"].iloc[-1])
    return f"""<svg viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="Equity curve">
<line x1="50" x2="{w-10}" y1="{py(0):.1f}" y2="{py(0):.1f}" class="zero"/>
<polyline points="{pts}" class="eq"/>
<text x="46" y="{py(hi)+4:.1f}" text-anchor="end">{hi:,.0f}</text>
<text x="46" y="{py(lo):.1f}" text-anchor="end">{lo:,.0f}</text>
<text x="50" y="{h-6}">{d0}</text><text x="{w-10}" y="{h-6}" text-anchor="end">{d1}</text></svg>"""


def _table(df: pd.DataFrame, index=False) -> str:
    if df is None or df.empty:
        return "<p class='muted'>none</p>"
    return df.to_html(index=index, border=0, classes="t", na_rep="", float_format=lambda v: f"{v:,.2f}")


def write(out: Path, res, cfg, run_info: dict) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    trades = pd.DataFrame(res.trades)
    daily = pd.DataFrame(res.daily)
    ivh = pd.DataFrame(res.ivhist)
    cands = pd.DataFrame(res.candidates)
    trades.to_csv(out / "trades.csv", index=False)
    daily.to_csv(out / "daily.csv", index=False)
    ivh.to_csv(out / "iv_history.csv", index=False)
    cands.to_csv(out / "candidates.csv", index=False)
    (out / "events.log").write_text("\n".join(res.log), encoding="utf-8")
    (out / "config.json").write_text(json.dumps(cfg.as_dict(), indent=2, default=str), encoding="utf-8")

    st = stats(trades, daily)
    by_reason, by_type = _group(trades, "exit_reason"), _group(trades, "type")
    blk = blockers(cands)
    liq = liquidity_hint(cands)

    lines = [f"Calendar backtest  {cfg.SYMBOL}  {run_info.get('from')} .. {run_info.get('to')}",
             f"data: {run_info.get('source')}", ""]
    lines += [f"{k:>20}: {v}" for k, v in st.items()]
    for title, df in (("By exit reason", by_reason), ("By type", by_type), ("Entry blockers (days)", blk)):
        lines += ["", title, df.to_string() if not df.empty else "  none"]
    lines += ["", liq]
    (out / "summary.txt").write_text("\n".join(lines), encoding="utf-8")

    show = ["id", "type", "strike", "entry_date", "exit_date", "days", "near_expiry", "far_expiry", "debit",
            "exit_value", "pnl_pct_debit", "net_pnl", "costs", "exit_reason", "entry_score", "entry_iv_near",
            "entry_iv_far", "entry_rv", "entry_far_iv_rank"]
    tshow = trades[[c for c in show if c in trades]] if not trades.empty else trades
    kpis = "".join(f"<div class='k'><span>{html.escape(k.replace('_', ' '))}</span><b>{v if v is not None else '-'}</b></div>"
                   for k, v in st.items())
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Calendar backtest {html.escape(cfg.SYMBOL)}</title>
<style>
:root{{--bg:#fbfaf7;--fg:#1f1d1a;--muted:#6b665e;--line:#e4e0d8;--acc:#2f5d8a;--card:#fff}}
@media (prefers-color-scheme:dark){{:root{{--bg:#16181b;--fg:#e8e6e1;--muted:#9a958c;--line:#2c2f34;--acc:#7fb0e0;--card:#1d2024}}}}
body{{background:var(--bg);color:var(--fg);font:14px/1.45 system-ui,Segoe UI,sans-serif;margin:0 auto;max-width:1200px;padding:20px 16px}}
h1{{font-size:20px;margin:0 0 4px}} h2{{font-size:15px;margin:26px 0 8px}} .muted{{color:var(--muted)}}
.kp{{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:8px}}
.k{{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:8px 10px}}
.k span{{display:block;color:var(--muted);font-size:12px}} .k b{{font-size:16px}}
.wrap{{overflow-x:auto}} table.t{{border-collapse:collapse;font-size:12.5px;width:100%}}
.t th,.t td{{border-bottom:1px solid var(--line);padding:4px 8px;text-align:right;white-space:nowrap}}
.t th{{color:var(--muted);font-weight:600}}
svg text{{fill:var(--muted);font-size:11px}} .eq{{fill:none;stroke:var(--acc);stroke-width:2}} .zero{{stroke:var(--line)}}
</style></head><body>
<h1>{html.escape(cfg.SYMBOL)} calendar spreads — sell month, buy month+{cfg.MONTH_OFFSET}</h1>
<p class="muted">{run_info.get('from')} to {run_info.get('to')} · data: {html.escape(str(run_info.get('source')))} ·
{cfg.LOTS} lot · stop -{cfg.STOP_PCT:g}% · target +{cfg.TARGET_PCT:g}% · time exit {cfg.TIME_EXIT_DAYS}d · min score {cfg.MIN_SCORE}</p>
<div class="kp">{kpis}</div>
<h2>Equity (₹, net of costs, marked to settlement)</h2>{_svg_equity(daily)}
<h2>By exit reason</h2><div class="wrap">{_table(by_reason, True)}</div>
<h2>By type</h2><div class="wrap">{_table(by_type, True)}</div>
<h2>Trades</h2><div class="wrap">{_table(tshow)}</div>
<h2>Entry blockers</h2><p class="muted">Days on which each rule failed for every candidate of that type.</p>
<div class="wrap">{_table(blk)}</div>
</body></html>"""
    (out / "report.html").write_text(page, encoding="utf-8")
    return st
