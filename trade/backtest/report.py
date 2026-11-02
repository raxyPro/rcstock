"""Backtest metrics and output files."""
from __future__ import annotations

import csv
import json
from collections import Counter, OrderedDict
from pathlib import Path

from .html_report import render_run_report, render_sweep_index


def _reason_bucket(reason: str) -> str:
    r = (reason or "").lower()
    if "combined sl" in r or "leg sl" in r:
        return "stop-loss"
    if r.startswith("target"):
        return "target"
    if "time exit" in r:
        return "time exit"
    if "expiry day" in r:
        return "expiry day exit"
    if "max loss" in r:
        return "max-loss cap"
    if "stale" in r:
        return "stale quotes"
    if "entry failed" in r or "planning failed" in r:
        return "entry failed"
    return r or "other"


def metrics(results) -> dict:
    trades = [r for r in results if r.legs]
    nets = [r.net for r in trades]
    wins = [x for x in nets if x > 0]
    losses = [x for x in nets if x <= 0]
    eq, peak, mdd = 0.0, 0.0, 0.0
    for x in nets:
        eq += x
        peak = max(peak, eq)
        mdd = min(mdd, eq - peak)
    longest = cur = 0
    for x in nets:
        cur = cur + 1 if x <= 0 else 0
        longest = max(longest, cur)
    monthly = OrderedDict()
    for r in trades:
        k = r.date.strftime("%Y-%m")
        monthly[k] = round(monthly.get(k, 0.0) + r.net, 2)
    reasons = Counter(_reason_bucket(r.reason) for r in trades)
    worst = min(trades, key=lambda r: r.net) if trades else None
    best = max(trades, key=lambda r: r.net) if trades else None
    return {
        "trading_days": len(results),
        "trades": len(trades),
        "no_trade_days": len(results) - len(trades),
        "net_pnl": round(sum(nets), 2),
        "gross_pnl": round(sum(r.gross for r in trades), 2),
        "charges": round(sum(r.charges for r in trades), 2),
        "avg_per_trade": round(sum(nets) / len(nets), 2) if nets else 0.0,
        "win_rate_pct": round(100 * len(wins) / len(nets), 1) if nets else 0.0,
        "avg_win": round(sum(wins) / len(wins), 2) if wins else 0.0,
        "avg_loss": round(sum(losses) / len(losses), 2) if losses else 0.0,
        "profit_factor": round(sum(wins) / -sum(losses), 2) if losses and sum(losses) < 0 else None,
        "max_drawdown": round(mdd, 2),
        "longest_losing_streak": longest,
        "best_day": f"{best.date} {best.net:,.0f}" if best else "",
        "worst_day": f"{worst.date} {worst.net:,.0f}" if worst else "",
        "worst_intraday_mtm": round(min((r.worst_mtm for r in trades), default=0.0), 2),
        "exit_reasons": dict(reasons),
        "monthly": dict(monthly),
    }


def summary_text(m: dict, title: str, params: dict, aborted: str | None) -> str:
    lines = [title, "=" * len(title)]
    if aborted:
        lines += [f"!! INCOMPLETE - {aborted}", "   Rerun the same command later; downloaded data is cached.", ""]
    lines.append("Parameters: " + ", ".join(f"{k}={v}" for k, v in params.items()))
    lines.append("")
    rows = [
        ("Trading days", m["trading_days"]), ("Trades", m["trades"]), ("No-trade days", m["no_trade_days"]),
        ("Net P&L (after charges)", f"Rs {m['net_pnl']:,.0f}"), ("Gross P&L", f"Rs {m['gross_pnl']:,.0f}"),
        ("Charges", f"Rs {m['charges']:,.0f}"), ("Avg per trade", f"Rs {m['avg_per_trade']:,.0f}"),
        ("Win rate", f"{m['win_rate_pct']}%"), ("Avg win / avg loss",
                                                f"Rs {m['avg_win']:,.0f} / Rs {m['avg_loss']:,.0f}"),
        ("Profit factor", m["profit_factor"]), ("Max drawdown", f"Rs {m['max_drawdown']:,.0f}"),
        ("Longest losing streak", f"{m['longest_losing_streak']} trades"),
        ("Best day", m["best_day"]), ("Worst day", m["worst_day"]),
        ("Worst intraday MTM", f"Rs {m['worst_intraday_mtm']:,.0f}"),
    ]
    w = max(len(k) for k, _ in rows)
    lines += [f"  {k:<{w}}  {v}" for k, v in rows]
    lines += ["", "Exit reasons:"] + [f"  {k:<16} {v}" for k, v in m["exit_reasons"].items()]
    lines += ["", "Monthly net P&L:"] + [f"  {k}  Rs {v:>10,.0f}" for k, v in m["monthly"].items()]
    return "\n".join(lines)


def write_outputs(out: Path, results, m: dict, text: str, params: dict):
    out.mkdir(parents=True, exist_ok=True)
    with (out / "trades.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date", "status", "expiry", "strike", "spot_entry", "entry_time", "exit_time",
                    "credit", "gross", "charges", "net", "worst_mtm", "best_mtm", "exit_reason"])
        for r in results:
            w.writerow([r.date, r.status, r.expiry or "", r.strike or "", r.spot_entry or "", r.entry_time,
                        r.exit_time, r.credit, r.gross, r.charges, r.net, r.worst_mtm, r.best_mtm, r.reason])
    with (out / "fills.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date", "time", "contract", "side", "qty", "price"])
        for r in results:
            for x in r.fills:
                w.writerow([x["time"].date(), x["time"].strftime("%H:%M"), x["contract"], x["side"], x["qty"], x["price"]])
    (out / "summary.txt").write_text(text, encoding="utf-8")
    (out / "summary.json").write_text(json.dumps({"params": params, "metrics": m}, indent=2, default=str))


SWEEP_COLS = ["trades", "net_pnl", "avg_per_trade", "win_rate_pct", "profit_factor", "max_drawdown",
              "longest_losing_streak", "worst_intraday_mtm"]


def write_sweep(out: Path, rows: list[tuple[dict, dict]]):
    keys = sorted({k for p, _ in rows for k in p})
    with (out / "sweep.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(keys + SWEEP_COLS)
        for p, m in rows:
            w.writerow([p.get(k) for k in keys] + [m.get(c) for c in SWEEP_COLS])
    hdr = keys + ["trades", "net_pnl", "win%", "PF", "max_DD"]
    table = [hdr] + [[str(p.get(k)) for k in keys] + [str(m["trades"]), f"{m['net_pnl']:,.0f}",
                                                      str(m["win_rate_pct"]), str(m["profit_factor"]),
                                                      f"{m['max_drawdown']:,.0f}"]
                     for p, m in sorted(rows, key=lambda x: -x[1]["net_pnl"])]
    widths = [max(len(r[i]) for r in table) for i in range(len(hdr))]
    return "\n".join("  ".join(c.rjust(widths[i]) for i, c in enumerate(r)) for r in table)


def write_html(out: Path, results, m: dict, params: dict, title: str, aborted=None, back_link=None):
    rs = lambda v: f"Rs {v:,.0f}"
    tiles = [("Net P&L (after charges)", rs(m["net_pnl"])), ("Trades", m["trades"]),
             ("Win rate", f"{m['win_rate_pct']}%"),
             ("Profit factor", m["profit_factor"] if m["profit_factor"] is not None else "-"),
             ("Max drawdown", rs(m["max_drawdown"])), ("Avg per trade", rs(m["avg_per_trade"])),
             ("Avg win", rs(m["avg_win"])), ("Avg loss", rs(m["avg_loss"])), ("Charges", rs(m["charges"])),
             ("Worst intraday MTM", rs(m["worst_intraday_mtm"])),
             ("Longest losing streak", m["longest_losing_streak"])] + \
            [(f"Exits: {k}", v) for k, v in m["exit_reasons"].items()]
    trades = [r for r in results if r.legs]
    eq, run = [], 0.0
    for r in trades:
        run += r.net
        eq.append((r.date.isoformat(), round(run, 2)))
    counts = {}
    for r in trades:
        k = r.date.strftime("%Y-%m")
        counts[k] = counts.get(k, 0) + 1
    monthly = [(k, v, counts.get(k, 0)) for k, v in m["monthly"].items()]
    day_cols = [{"name": "Date"}, {"name": "Status"}, {"name": "Expiry"}, {"name": "Strike", "num": True},
                {"name": "Spot", "num": True}, {"name": "Entry"}, {"name": "Exit"},
                {"name": "Credit", "num": True, "money": True}, {"name": "Gross", "num": True, "money": True},
                {"name": "Charges", "num": True, "money": True}, {"name": "Net P&L", "num": True, "money": True, "pnl": True},
                {"name": "Worst MTM", "num": True, "money": True}, {"name": "Best MTM", "num": True, "money": True},
                {"name": "Exit reason"}]
    day_rows = [[str(r.date), r.status, str(r.expiry or ""), r.strike or "", r.spot_entry or "", r.entry_time,
                 r.exit_time, r.credit, r.gross, r.charges, r.net if r.legs else "", r.worst_mtm, r.best_mtm, r.reason]
                for r in results]
    fill_cols = [{"name": "Date"}, {"name": "Time"}, {"name": "Contract"}, {"name": "Side"},
                 {"name": "Qty", "num": True}, {"name": "Price", "num": True}]
    fill_rows = [[str(x["time"].date()), x["time"].strftime("%H:%M"), x["contract"], x["side"], x["qty"], x["price"]]
                 for r in results for x in r.fills]
    render_run_report(out / "report.html", title=title, subtitle=f"{len(results)} trading days",
                      params=params, tiles=tiles, equity=eq, monthly=monthly,
                      warning=f"Incomplete: {aborted}. Rerun the same command later; data is cached." if aborted else None,
                      tables=[{"title": f"All trades, one per day ({len(day_rows)} days)", "cols": day_cols, "rows": day_rows},
                              {"title": f"Every fill ({len(fill_rows)})", "cols": fill_cols, "rows": fill_rows}],
                      back_link=back_link)


def write_sweep_html(run_dir: Path, rows, dirs, title):
    keys = list(dict.fromkeys(k for p, _ in rows for k in p))
    cols = [{"name": k} for k in keys] + [{"name": "Trades", "num": True},
            {"name": "Net P&L", "num": True, "money": True, "pnl": True}, {"name": "Win %", "num": True},
            {"name": "Profit factor", "num": True}, {"name": "Max DD", "num": True, "money": True},
            {"name": "Worst MTM", "num": True, "money": True}, {"name": "Report", "link": True}]
    data = [[str(p.get(k)) for k in keys] + [m["trades"], m["net_pnl"], m["win_rate_pct"], m["profit_factor"],
             m["max_drawdown"], m["worst_intraday_mtm"], f"{d}/report.html"] for (p, m), d in zip(rows, dirs)]
    render_sweep_index(run_dir / "index.html", title=title, subtitle=f"{len(rows)} runs", cols=cols, rows=data)
