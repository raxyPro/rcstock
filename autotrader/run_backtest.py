"""
Backtest a strategy over the last N months of real 1-minute data.

    python run_backtest.py --months 6
    python run_backtest.py --months 3 --set SL_PCT=40 --set EXIT_TIME=15:00
    python run_backtest.py --months 6 --sweep SL_PCT=30,50,70 --sweep EXIT_TIME=14:00,15:00
    python run_backtest.py --from 2026-04-01 --to 2026-09-30
    python run_backtest.py --months 2 --source synthetic        # offline test of the pipeline

The strategy and engine are the same classes run.py trades live with; only the broker
(historical candles) and the clock (simulated) are swapped. Strategy parameters come from
settings.py, overridden by --set / --sweep. Results go to backtests/<run>/.
"""
from __future__ import annotations

import argparse
import datetime as dt
import itertools
import logging
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
os.chdir(HERE)

import settings  # noqa: E402
from backtest.data import BreezeHistory, SyntheticHistory  # noqa: E402
from backtest.report import metrics, summary_text, write_html, write_outputs, write_sweep, write_sweep_html  # noqa: E402
from backtest.runner import Backtester, make_cfg, weekdays  # noqa: E402
from strategies import BAR_STRATEGIES, STRATEGIES  # noqa: E402


def parse_value(v: str):
    low = v.lower()
    if low in ("true", "false"):
        return low == "true"
    if low in ("none", "null"):
        return None
    for cast in (int, float):
        try:
            return cast(v)
        except ValueError:
            pass
    return v


def parse_kv(items, multi=False, allowed=None):
    out = {}
    for it in items or []:
        if "=" not in it:
            sys.exit(f"bad parameter '{it}', expected KEY=VALUE")
        k, v = it.split("=", 1)
        k = k.strip().upper()
        if allowed is not None:
            if k not in allowed:
                sys.exit(f"unknown parameter '{k}' - valid: {', '.join(sorted(allowed))}")
        elif not hasattr(settings, k) and k not in ("BACKTEST_POLL_SECONDS", "BACKTEST_CHARGES"):
            sys.exit(f"unknown setting '{k}' (must exist in settings.py)")
        out[k] = [parse_value(x.strip()) for x in v.split(",")] if multi else parse_value(v.strip())
    return out


def months_back(end: dt.date, n: int) -> dt.date:
    y, m = end.year, end.month - n
    while m <= 0:
        m += 12
        y -= 1
    day = min(end.day, [31, 29 if y % 4 == 0 and (y % 100 or y % 400 == 0) else 28,
                        31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1])
    return dt.date(y, m, day) + dt.timedelta(days=1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--strategy", choices=list(STRATEGIES) + list(BAR_STRATEGIES), default="short_straddle")
    ap.add_argument("--timeframe", help="bar strategies: 15m, 60m, 1d (comma list to compare)")
    ap.add_argument("--csv", help="bar strategies: use your own OHLC CSV instead of Breeze")
    ap.add_argument("--months", type=int, default=6, help="last N months up to --to (default 6)")
    ap.add_argument("--from", dest="start", help="start date YYYY-MM-DD (overrides --months)")
    ap.add_argument("--to", dest="end", help="end date YYYY-MM-DD (default: yesterday)")
    ap.add_argument("--set", action="append", metavar="KEY=VALUE", help="override a setting")
    ap.add_argument("--sweep", action="append", metavar="KEY=V1,V2", help="try several values")
    ap.add_argument("--source", choices=["breeze", "synthetic"], default="breeze")
    ap.add_argument("--out", default="backtests", help="output folder (default backtests/)")
    ap.add_argument("--seed", type=int, default=1, help="synthetic source seed")
    args = ap.parse_args()

    end = dt.date.fromisoformat(args.end) if args.end else dt.date.today() - dt.timedelta(days=1)
    start = dt.date.fromisoformat(args.start) if args.start else months_back(end, args.months)
    if start > end:
        sys.exit("start date is after end date")
    if args.strategy in BAR_STRATEGIES:
        return run_bar(args, start, end)
    fixed = parse_kv(args.set)
    sweep = parse_kv(args.sweep, multi=True)

    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = Path(args.out) / f"{stamp}_{args.strategy}"
    run_dir.mkdir(parents=True, exist_ok=True)

    logging.basicConfig(level=logging.INFO, handlers=[logging.FileHandler(run_dir / "backtest.log", encoding="utf-8")],
                        format="%(asctime)s %(levelname)-7s %(name)-9s %(message)s")

    n_days = sum(1 for _ in weekdays(start, end))
    print(f"Backtest {args.strategy}: {start} -> {end} ({n_days} weekdays), source={args.source}")
    print(f"Output: {run_dir.resolve()}")

    if args.source == "breeze":
        from run import breeze_from_env
        broker = breeze_from_env()
        cache = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "autotrade" / "history"
        source = BreezeHistory(broker, cache)
        print(f"Data cache: {cache}")
        print(f"First run needs about {n_days * 3} API calls (3 per day); cached days cost none. "
              f"ICICI allows 5,000/day.")
    else:
        source = SyntheticHistory(seed=args.seed)
        print("SYNTHETIC DATA - for testing the backtester only, results mean nothing.")

    combos = [dict(zip(sweep, vals)) for vals in itertools.product(*sweep.values())] if sweep else [{}]
    strategy_cls = STRATEGIES[args.strategy]
    sweep_rows = []
    straddle_dirs = []

    for ci, combo in enumerate(combos, 1):
        params = {**fixed, **combo}
        cfg = make_cfg(settings, params)
        shown = {k: getattr(cfg, k) for k in ("ENTRY_TIME", "EXIT_TIME", "SL_MODE", "SL_PCT", "HEDGE_WINGS",
                                               "LOTS", "LOT_SIZE", "MAX_LOSS_RS") if hasattr(cfg, k)}
        shown.update(params)
        sub = ("run_" + "_".join(f"{k}-{v}" for k, v in combo.items()).replace(":", "")) if combo else ""
        out = run_dir / sub
        straddle_dirs.append(sub)
        if combo:
            print(f"\n[{ci}/{len(combos)}] " + ", ".join(f"{k}={v}" for k, v in combo.items()))

        def progress(i, n, day, r):
            if r is None:
                return
            pnl = f"{r.net:>9,.0f}" if r.legs else " " * 9
            print(f"  {day}  {r.status:<7} {pnl}  {r.reason[:70]}")

        bt = Backtester(cfg, strategy_cls, source, journal_path=out / "journal.csv", progress=progress)
        out.mkdir(parents=True, exist_ok=True)
        results, aborted = bt.run(start, end)
        m = metrics(results)
        text = summary_text(m, f"{args.strategy}  {start} -> {end}", shown, aborted)
        write_outputs(out, results, m, text, shown)
        write_html(out, results, m, shown, f"{args.strategy}  {start} -> {end}", aborted,
                   back_link="../index.html" if combo else None)
        print("\n" + text)
        sweep_rows.append((combo, m))
        if aborted:
            break

    if sweep:
        table = write_sweep(run_dir, sweep_rows)
        write_sweep_html(run_dir, sweep_rows, straddle_dirs[:len(sweep_rows)], f"{args.strategy}  {start} -> {end}")
        print("\nSWEEP RESULTS (best first)\n" + table)
        print(f"\nsaved {run_dir / 'sweep.csv'}")
        print(f"HTML report: {(run_dir / 'index.html').resolve()}")
    else:
        print(f"\nHTML report: {(run_dir / 'report.html').resolve()}")
    if args.source == "breeze":
        print(f"\nAPI calls this run: {source.api_calls}, cache hits: {source.cache_hits}")


# ============================================================================ bar strategies
def run_bar(args, start: dt.date, end: dt.date):
    import math

    from backtest.bar_engine import ENGINE_DEFAULTS, run_bars
    from backtest.bar_report import (bar_metrics, bar_summary, write_bar_html, write_bar_outputs, write_bar_sweep,
                                     write_bar_sweep_html)
    from backtest.bars import BreezeBars, CsvBars, SyntheticBars, norm_tf

    cls = BAR_STRATEGIES[args.strategy]
    allowed = set(ENGINE_DEFAULTS) | set(cls.DEFAULTS)
    fixed = parse_kv(args.set, allowed=allowed)
    sweep = parse_kv(args.sweep, multi=True, allowed=allowed)
    if args.timeframe:
        tfs = [norm_tf(x.strip()) for x in args.timeframe.split(",")]
        if len(tfs) > 1:
            sweep = {"TIMEFRAME": tfs, **sweep}
        else:
            fixed["TIMEFRAME"] = tfs[0]
    if "TIMEFRAME" in sweep:
        sweep["TIMEFRAME"] = [norm_tf(x) for x in sweep["TIMEFRAME"]]

    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = Path(args.out) / f"{stamp}_{args.strategy}"
    run_dir.mkdir(parents=True, exist_ok=True)
    print(f"Backtest {args.strategy}: {start} -> {end}")
    print(f"Output: {run_dir.resolve()}")

    if args.csv:
        source = CsvBars(args.csv)
        print(f"Data: {args.csv}")
    elif args.source == "synthetic":
        source = SyntheticBars(seed=args.seed)
        print("SYNTHETIC DATA - for testing the backtester only, results mean nothing.")
    else:
        from run import breeze_from_env
        cache = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "autotrade" / "history"
        source = BreezeBars(breeze_from_env(), cache)
        print(f"Data: Breeze Nifty index candles, cache {cache}")

    combos = [dict(zip(sweep, vals)) for vals in itertools.product(*sweep.values())] if sweep else [{}]
    bar_cache = {}
    rows = []
    dirs = []
    for ci, combo in enumerate(combos, 1):
        params = {**ENGINE_DEFAULTS, **cls.DEFAULTS, **fixed, **combo}
        params["TIMEFRAME"] = norm_tf(params["TIMEFRAME"])
        strat = cls({k: params[k] for k in cls.DEFAULTS})
        tf = params["TIMEFRAME"]

        per_day = {"5m": 75, "15m": 25, "30m": 13, "60m": 7, "1d": 1}[tf]
        warm_days = math.ceil((strat.warmup_bars + 5) / per_day * 1.6) + 10
        fetch_from = start - dt.timedelta(days=warm_days)
        key = (tf, fetch_from)
        if key not in bar_cache:
            if isinstance(source, BreezeBars):
                need = source.calls_needed(tf, fetch_from, end)
                if need:
                    print(f"  downloading {tf}: {need} API call(s) ...")
            bar_cache[key] = source.bars("NIFTY", tf, fetch_from, end)
        bars = bar_cache[key]
        if not [b for b in bars if start <= b.t.date() <= end]:
            sys.exit(f"no {tf} data between {start} and {end}")

        res = run_bars(bars, strat, params, start, end)
        m = bar_metrics(res)
        shown = {k: params[k] for k in ("TIMEFRAME", "FAST", "SLOW", "MA_TYPE", "QTY", "ALLOW_SHORT",
                                        "FILL", "COST_PROFILE", "SQUARE_OFF_EOD") if k in params}
        shown.update(combo)
        title = f"{args.strategy} {tf}  {start} -> {end}"
        text = bar_summary(m, title, shown, res)
        sub = ("run_" + "_".join(f"{k}-{v}" for k, v in combo.items())) if combo else ""
        out = run_dir / sub
        write_bar_outputs(out, res, m, text, shown)
        write_bar_html(out, res, m, shown, title=title, back_link="../index.html" if combo else None)
        dirs.append(sub)
        if combo:
            print(f"\n[{ci}/{len(combos)}] " + ", ".join(f"{k}={v}" for k, v in combo.items()))
        print("\n" + text)
        rows.append((combo, m))

    if sweep:
        print("\nCOMPARISON (best first)\n" + write_bar_sweep(run_dir, rows))
        write_bar_sweep_html(run_dir, rows, dirs, f"{args.strategy}  {start} -> {end}")
        print(f"\nsaved {run_dir / 'sweep.csv'}")
        print(f"HTML report: {(run_dir / 'index.html').resolve()}")
    else:
        print(f"\nHTML report: {(run_dir / 'report.html').resolve()}")
    if isinstance(source, BreezeBars):
        print(f"\nAPI calls this run: {source.api_calls}, cache hits: {source.cache_hits}")


if __name__ == "__main__":
    main()
