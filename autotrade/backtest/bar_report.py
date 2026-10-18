"""Metrics and output files for bar backtests."""
from __future__ import annotations

import csv
import json
from collections import OrderedDict
from pathlib import Path

from .bar_engine import BarResult
from .html_report import render_run_report, render_sweep_index


def bar_metrics(r: BarResult) -> dict:
    t = r.trades
    nets = [x.net for x in t]
    wins = [x for x in nets if x > 0]
    losses = [x for x in nets if x <= 0]
    peak, mdd = 0.0, 0.0
    for _, eq in r.equity:
        peak = max(peak, eq)
        mdd = min(mdd, eq - peak)
    streak = longest = 0
    for x in nets:
        streak = streak + 1 if x <= 0 else 0
        longest = max(longest, streak)
    monthly = OrderedDict()
    for x in t:
        k = x.exit_time.strftime("%Y-%m")
        monthly[k] = round(monthly.get(k, 0.0) + x.net, 2)
    best = max(t, key=lambda x: x.net) if t else None
    worst = min(t, key=lambda x: x.net) if t else None
    return {
        "bars": r.bars,
        "trades": len(t),
        "net_pnl": round(sum(nets), 2),
        "gross_pnl": round(sum(x.gross for x in t), 2),
        "charges": round(sum(x.charges for x in t), 2),
        "avg_per_trade": round(sum(nets) / len(nets), 2) if nets else 0.0,
        "win_rate_pct": round(100 * len(wins) / len(nets), 1) if nets else 0.0,
        "avg_win": round(sum(wins) / len(wins), 2) if wins else 0.0,
        "avg_loss": round(sum(losses) / len(losses), 2) if losses else 0.0,
        "profit_factor": round(sum(wins) / -sum(losses), 2) if losses and sum(losses) < 0 else None,
        "max_drawdown": round(mdd, 2),
        "longest_losing_streak": longest,
        "avg_bars_held": round(sum(x.bars_held for x in t) / len(t), 1) if t else 0.0,
        "time_in_market_pct": round(100 * r.bars_in_market / r.bars, 1) if r.bars else 0.0,
        "buy_hold_net": r.buy_hold_net,
        "best_trade": f"{best.entry_time:%Y-%m-%d} {best.net:,.0f}" if best else "",
        "worst_trade": f"{worst.entry_time:%Y-%m-%d} {worst.net:,.0f}" if worst else "",
        "monthly": dict(monthly),
    }


def bar_summary(m: dict, title: str, params: dict, r: BarResult) -> str:
    span = f"{r.first_bar.t:%Y-%m-%d} -> {r.last_bar.t:%Y-%m-%d}" if r.first_bar else "no data"
    lines = [title, "=" * len(title), f"Data: {span}, {m['bars']} candles", "",
             "Parameters: " + ", ".join(f"{k}={v}" for k, v in params.items()), ""]
    rows = [
        ("Trades", m["trades"]),
        ("Net P&L (after charges)", f"Rs {m['net_pnl']:,.0f}"),
        ("Gross P&L", f"Rs {m['gross_pnl']:,.0f}"),
        ("Charges", f"Rs {m['charges']:,.0f}"),
        ("Avg per trade", f"Rs {m['avg_per_trade']:,.0f}"),
        ("Win rate", f"{m['win_rate_pct']}%"),
        ("Avg win / avg loss", f"Rs {m['avg_win']:,.0f} / Rs {m['avg_loss']:,.0f}"),
        ("Profit factor", m["profit_factor"]),
        ("Max drawdown (MTM)", f"Rs {m['max_drawdown']:,.0f}"),
        ("Longest losing streak", f"{m['longest_losing_streak']} trades"),
        ("Avg candles held", m["avg_bars_held"]),
        ("Time in market", f"{m['time_in_market_pct']}%"),
        ("Buy & hold, same qty", f"Rs {m['buy_hold_net']:,.0f}"),
        ("Best trade", m["best_trade"]),
        ("Worst trade", m["worst_trade"]),
    ]
    w = max(len(k) for k, _ in rows)
    lines += [f"  {k:<{w}}  {v}" for k, v in rows]
    lines += ["", "Monthly net P&L (by exit month):"] + [f"  {k}  Rs {v:>10,.0f}" for k, v in m["monthly"].items()]
    return "\n".join(lines)


def write_bar_outputs(out: Path, r: BarResult, m: dict, text: str, params: dict):
    out.mkdir(parents=True, exist_ok=True)
    with (out / "trades.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["side", "entry_time", "entry_price", "exit_time", "exit_price", "qty", "points",
                    "gross", "charges", "net", "candles_held", "entry_reason", "exit_reason"])
        for x in r.trades:
            w.writerow([x.side, f"{x.entry_time:%Y-%m-%d %H:%M}", x.entry_price, f"{x.exit_time:%Y-%m-%d %H:%M}",
                        x.exit_price, x.qty, round(x.points, 2), x.gross, x.charges, x.net, x.bars_held,
                        x.entry_reason, x.exit_reason])
    with (out / "equity.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["time", "equity_rs"])
        for t, eq in r.equity:
            w.writerow([f"{t:%Y-%m-%d %H:%M}", eq])
    (out / "summary.txt").write_text(text, encoding="utf-8")
    (out / "summary.json").write_text(json.dumps({"params": params, "metrics": m}, indent=2, default=str))


def write_bar_html(out: Path, r: BarResult, m: dict, params: dict, title: str | None = None, back_link=None):
    rs = lambda v: f"Rs {v:,.0f}"
    tiles = [("Net P&L (after charges)", rs(m["net_pnl"])), ("Buy & hold, same qty", rs(m["buy_hold_net"])),
             ("Trades", m["trades"]), ("Win rate", f"{m['win_rate_pct']}%"),
             ("Profit factor", m["profit_factor"] if m["profit_factor"] is not None else "-"),
             ("Max drawdown", rs(m["max_drawdown"])), ("Avg win", rs(m["avg_win"])), ("Avg loss", rs(m["avg_loss"])),
             ("Charges", rs(m["charges"])), ("Time in market", f"{m['time_in_market_pct']}%"),
             ("Longest losing streak", m["longest_losing_streak"]), ("Avg candles held", m["avg_bars_held"])]
    counts = {}
    for x in r.trades:
        k = x.exit_time.strftime("%Y-%m")
        counts[k] = counts.get(k, 0) + 1
    monthly = [(k, v, counts.get(k, 0)) for k, v in m["monthly"].items()]
    cols = [{"name": "#", "num": True}, {"name": "Side"}, {"name": "Entry time"}, {"name": "Entry", "num": True},
            {"name": "Exit time"}, {"name": "Exit", "num": True}, {"name": "Qty", "num": True},
            {"name": "Points", "num": True}, {"name": "Gross", "num": True, "money": True},
            {"name": "Charges", "num": True, "money": True}, {"name": "Net P&L", "num": True, "money": True, "pnl": True},
            {"name": "Candles", "num": True}, {"name": "Entry reason"}, {"name": "Exit reason"}]
    rows = [[i, x.side, f"{x.entry_time:%Y-%m-%d %H:%M}", x.entry_price, f"{x.exit_time:%Y-%m-%d %H:%M}",
             x.exit_price, x.qty, round(x.points, 2), x.gross, x.charges, x.net, x.bars_held,
             x.entry_reason, x.exit_reason] for i, x in enumerate(r.trades, 1)]
    span = f"{r.first_bar.t:%Y-%m-%d} to {r.last_bar.t:%Y-%m-%d}, {m['bars']} candles" if r.first_bar else ""
    render_run_report(out / "report.html", title=title or f"SMA cross {params.get('TIMEFRAME', '')}",
                      subtitle=span, params=params, tiles=tiles, equity=r.equity, monthly=monthly,
                      benchmark=r.buy_hold_equity, benchmark_name=f"Buy & hold {r.trades[0].qty if r.trades else ''}",
                      tables=[{"title": f"All trades ({len(rows)})", "cols": cols, "rows": rows}], back_link=back_link)


def write_bar_sweep_html(run_dir: Path, rows, combos_dirs, title):
    keys = list(dict.fromkeys(k for p, _ in rows for k in p))
    cols = [{"name": k} for k in keys] + [{"name": "Trades", "num": True},
            {"name": "Net P&L", "num": True, "money": True, "pnl": True}, {"name": "Win %", "num": True},
            {"name": "Profit factor", "num": True}, {"name": "Max DD", "num": True, "money": True},
            {"name": "In market %", "num": True}, {"name": "Buy & hold", "num": True, "money": True},
            {"name": "Report", "link": True}]
    data = [[str(p.get(k)) for k in keys] + [m["trades"], m["net_pnl"], m["win_rate_pct"], m["profit_factor"],
             m["max_drawdown"], m["time_in_market_pct"], m["buy_hold_net"], f"{d}/report.html"]
            for (p, m), d in zip(rows, combos_dirs)]
    render_sweep_index(run_dir / "index.html", title=title, subtitle=f"{len(rows)} runs", cols=cols, rows=data)


BAR_SWEEP_COLS = ["trades", "net_pnl", "win_rate_pct", "profit_factor", "max_drawdown", "avg_bars_held",
                  "time_in_market_pct", "buy_hold_net"]


def write_bar_sweep(out: Path, rows):
    keys = list(dict.fromkeys(k for p, _ in rows for k in p))
    with (out / "sweep.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(keys + BAR_SWEEP_COLS)
        for p, m in rows:
            w.writerow([p.get(k) for k in keys] + [m.get(c) for c in BAR_SWEEP_COLS])
    hdr = keys + ["trades", "net_pnl", "win%", "PF", "max_DD", "in_mkt%", "buy&hold"]
    table = [hdr] + [[str(p.get(k)) for k in keys] +
                     [str(m["trades"]), f"{m['net_pnl']:,.0f}", str(m["win_rate_pct"]), str(m["profit_factor"]),
                      f"{m['max_drawdown']:,.0f}", str(m["time_in_market_pct"]), f"{m['buy_hold_net']:,.0f}"]
                     for p, m in sorted(rows, key=lambda x: -x[1]["net_pnl"])]
    widths = [max(len(r[i]) for r in table) for i in range(len(hdr))]
    return "\n".join("  ".join(c.rjust(widths[i]) for i, c in enumerate(row)) for row in table)
