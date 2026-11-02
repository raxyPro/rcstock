"""
Strategy-file trader: one strategy file -> backtest it, then autotrade it.

    python trader.py list
    python trader.py show      short_nifty_straddle
    python trader.py backtest  short_nifty_straddle                 # period/params from the file's [backtest]
    python trader.py backtest  short_nifty_straddle --months 3 --set exit.stop_loss_pct=30
    python trader.py autotrade short_nifty_straddle                 # mode from the file's [live] (default paper)
    python trader.py autotrade nifty_ma_cross_15m --mode live

Strategy files live in strategies/defs/*.toml - copy one to make a new strategy.
From Python:  from trader import backtest, autotrade
"""
from __future__ import annotations

import argparse
import datetime as dt
import itertools
import logging
import os
import sys
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
os.chdir(HERE)

import settings  # noqa: E402
from strategies.spec import SpecError, load_spec  # noqa: E402

DEFS = HERE / "strategies" / "defs"
log = logging.getLogger("trader")


# ============================================================================ helpers
def resolve(path_or_name: str) -> Path:
    p = Path(path_or_name)
    for cand in (p, DEFS / p, DEFS / f"{p}.toml"):
        if cand.exists():
            return cand
    raise SystemExit(f"strategy file '{path_or_name}' not found (looked in {DEFS})")


def _value(v: str):
    low = v.lower()
    if low in ("true", "false"):
        return low == "true"
    for cast in (int, float):
        try:
            return cast(v)
        except ValueError:
            pass
    return v


def _period(spec, months=None, start=None, end=None):
    bt = spec.backtest
    end = dt.date.fromisoformat(str(end or bt.get("to") or (dt.date.today() - dt.timedelta(days=1))))
    if start or bt.get("from"):
        start = dt.date.fromisoformat(str(start or bt["from"]))
    else:
        n = int(months or bt.get("months", 6))
        y, m = end.year, end.month - n
        while m <= 0:
            m, y = m + 12, y - 1
        start = dt.date(y, m, min(end.day, 28)) + dt.timedelta(days=1)
    return start, end


def _breeze():
    from run import breeze_from_env
    return breeze_from_env()


def _history_dir() -> Path:
    return Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "autotrade" / "history"


def _engine_cfg(spec, mode: str, out_dir: Path | None = None) -> types.SimpleNamespace:
    """Settings the shared Engine needs, taken from settings.py and the strategy file."""
    base = {k: getattr(settings, k) for k in dir(settings) if k.isupper()}
    live, bt = spec.live, spec.backtest
    base.update(
        MODE=mode,
        MAX_LOSS_RS=spec.max_loss_rs,
        POLL_SECONDS=int(bt.get("poll_seconds", 60)) if mode == "backtest" else int(live.get("poll_seconds", 10)),
        PAPER_SLIPPAGE_PCT=float(bt.get("slippage_pct", 0.5)) if mode == "backtest"
        else float(live.get("paper_slippage_pct", getattr(settings, "PAPER_SLIPPAGE_PCT", 0.5))),
        LOG_DIR=str(out_dir or getattr(settings, "LOG_DIR", "logs")),
    )
    if mode == "backtest":
        base["KILL_FILE"] = "__no_kill_file_in_backtest__"
        base["STALE_QUOTE_EXIT_SECONDS"] = max(base.get("STALE_QUOTE_EXIT_SECONDS", 120), 3 * base["POLL_SECONDS"])
        if "charges" in bt:
            base["BACKTEST_CHARGES"] = dict(bt["charges"])
    return types.SimpleNamespace(**base)


# ============================================================================ BACKTEST
def backtest(strategy_file: str, *, months: int | None = None, start: str | None = None, end: str | None = None,
             overrides: dict | None = None, instrument: str | None = None, synthetic: bool = False,
             out: str = "backtests") -> Path:
    """Backtest a strategy file. Returns the output folder (open report.html / index.html in it)."""
    path = resolve(strategy_file)
    spec = load_spec(path, overrides)
    t0, t1 = _period(spec, months, start, end)
    sweep = {k: (v if isinstance(v, list) else [v]) for k, v in spec.backtest.get("sweep", {}).items()}
    combos = [dict(zip(sweep, vals)) for vals in itertools.product(*sweep.values())] if sweep else [{}]
    insts = [instrument.upper()] if instrument else spec.instruments

    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = Path(out) / f"{stamp}_{path.stem}"
    run_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO, force=True,
                        handlers=[logging.FileHandler(run_dir / "backtest.log", encoding="utf-8")],
                        format="%(asctime)s %(levelname)-7s %(name)-9s %(message)s")
    print(spec.summary())
    print(f"Backtest {t0} -> {t1}  |  {len(combos)} parameter set(s) x {len(insts)} instrument(s)")
    print(f"Output: {run_dir.resolve()}")
    if synthetic:
        print("SYNTHETIC DATA - for testing the pipeline only, results mean nothing.")

    breeze = None if synthetic else _breeze()
    index_rows = []
    for inst in insts:
        for combo in combos:
            cspec = load_spec(path, {**(overrides or {}), **combo})
            label = "_".join([inst] + [f"{k.split('.')[-1]}-{v}" for k, v in combo.items()]).replace(":", "")
            sub = run_dir / label if (len(insts) > 1 or combo) else run_dir
            if cspec.is_straddle:
                m = _bt_straddle(cspec, inst, t0, t1, sub, breeze, synthetic, back=sub != run_dir)
            else:
                m = _bt_bars(cspec, inst, t0, t1, sub, breeze, synthetic, back=sub != run_dir)
            index_rows.append(({"instrument": inst, **{k.split(".")[-1]: v for k, v in combo.items()}}, m,
                               sub.relative_to(run_dir).as_posix() if sub != run_dir else "."))
            if m.get("_aborted"):
                break

    if len(index_rows) > 1:
        _write_index(run_dir, spec, index_rows, t0, t1)
        print(f"\nHTML report (all runs): {(run_dir / 'index.html').resolve()}")
    else:
        print(f"\nHTML report: {(run_dir / 'report.html').resolve()}")
    return run_dir


def _bt_straddle(spec, inst, t0, t1, out, breeze, synthetic, back):
    from backtest.data import BreezeHistory, SyntheticHistory
    from backtest.report import metrics, summary_text, write_html, write_outputs
    from backtest.runner import Backtester
    from strategies.option_straddle import OptionStraddle

    out.mkdir(parents=True, exist_ok=True)
    source = SyntheticHistory(seed=int(spec.backtest.get("seed", 1))) if synthetic else BreezeHistory(breeze, _history_dir())
    cfg = _engine_cfg(spec, "backtest", out)
    und = spec.instrument(inst)["breeze"]
    cfg.UNDERLYING = und

    def progress(i, n, day, r):
        if r is not None:
            pnl = f"{r.net:>9,.0f}" if r.legs else " " * 9
            print(f"  {r.date}  {r.status:<7} {pnl}  {r.reason[:70]}")

    print(f"\n== {inst} ==")
    bt = Backtester(cfg, lambda cal: OptionStraddle(spec, inst, cal), source, journal_path=out / "journal.csv",
                    progress=progress, underlying=und)
    results, aborted = bt.run(t0, t1)
    m = metrics(results)
    params = {"instrument": inst, "type": spec.type, "style": spec.style,
              "entry": f"{spec.entry_period} {spec.entry_time:%H:%M}", "exit": f"{spec.exit_period} {spec.exit_time:%H:%M}",
              "stop_loss_pct": spec.stop_loss_pct, "sl_mode": spec.sl_mode, "target_pct": spec.target_pct,
              "lots": spec.lots, "lot_size": spec.instrument(inst)["lot"], "expiry": spec.expiry,
              "slippage_pct": cfg.PAPER_SLIPPAGE_PCT}
    title = f"{spec.name} - {inst}  {t0} -> {t1}"
    text = summary_text(m, title, params, aborted)
    write_outputs(out, results, m, text, params)
    write_html(out, results, m, params, title, aborted, back_link="../index.html" if back else None)
    print("\n" + text)
    if not synthetic:
        print(f"\nAPI calls: {source.api_calls}, cache hits: {source.cache_hits}")
    m["_aborted"] = aborted
    return m


def _bt_bars(spec, inst, t0, t1, out, breeze, synthetic, back):
    import math

    from backtest.bar_engine import run_bars
    from backtest.bar_report import bar_metrics, bar_summary, write_bar_html, write_bar_outputs
    from backtest.bars import BreezeBars, CsvBars, SyntheticBars, norm_tf
    from strategies.sma_cross import SmaCross

    out.mkdir(parents=True, exist_ok=True)
    sig, bt = spec.signal, spec.backtest
    info = spec.instrument(inst)
    params = {"TIMEFRAME": norm_tf(sig["timeframe"]), "QTY": info["lot"] * spec.lots,
              "FILL": bt.get("fill", "next_open"), "SLIPPAGE_PCT": float(bt.get("slippage_pct", 0.01)),
              "COST_PROFILE": bt.get("cost_profile", "futures"), "SQUARE_OFF_EOD": spec.style == "intraday"}
    strat = SmaCross({"FAST": int(sig["fast"]), "SLOW": int(sig["slow"]), "MA_TYPE": sig.get("ma_type", "sma"),
                      "ALLOW_SHORT": bool(sig.get("allow_short", False)),
                      "ENTER_ON_START": bool(sig.get("enter_on_start", False))})
    if bt.get("csv"):
        source = CsvBars(bt["csv"])
    elif synthetic:
        source = SyntheticBars(seed=int(bt.get("seed", 1)))
    else:
        source = BreezeBars(breeze, _history_dir())
    tf = params["TIMEFRAME"]
    per_day = {"5m": 75, "15m": 25, "30m": 13, "60m": 7, "1d": 1}[tf]
    fetch_from = t0 - dt.timedelta(days=math.ceil((strat.warmup_bars + 5) / per_day * 1.6) + 10)
    print(f"\n== {inst} {tf} ==")
    bars = source.bars(info["breeze"], tf, fetch_from, t1)
    res = run_bars(bars, strat, params, t0, t1)
    m = bar_metrics(res)
    shown = {"instrument": inst, "timeframe": tf, "fast": sig["fast"], "slow": sig["slow"],
             "ma_type": sig.get("ma_type", "sma"), "allow_short": sig.get("allow_short", False), "qty": params["QTY"],
             "style": spec.style, "fill": params["FILL"], "cost_profile": params["COST_PROFILE"]}
    title = f"{spec.name} - {inst} {tf}  {t0} -> {t1}"
    text = bar_summary(m, title, shown, res)
    write_bar_outputs(out, res, m, text, shown)
    write_bar_html(out, res, m, shown, title=title, back_link="../index.html" if back else None)
    print("\n" + text)
    if isinstance(source, BreezeBars):
        print(f"\nAPI calls: {source.api_calls}, cache hits: {source.cache_hits}")
    return m


def _write_index(run_dir, spec, rows, t0, t1):
    from backtest.html_report import render_sweep_index
    keys = list(dict.fromkeys(k for p, _, _ in rows for k in p))
    cols = [{"name": k} for k in keys] + [
        {"name": "Trades", "num": True}, {"name": "Net P&L", "num": True, "money": True, "pnl": True},
        {"name": "Win %", "num": True}, {"name": "Profit factor", "num": True},
        {"name": "Max DD", "num": True, "money": True}, {"name": "Report", "link": True}]
    data = [[str(p.get(k, "")) for k in keys] + [m["trades"], m["net_pnl"], m["win_rate_pct"], m["profit_factor"],
             m["max_drawdown"], f"{d}/report.html"] for p, m, d in rows]
    render_sweep_index(run_dir / "index.html", title=f"{spec.name}  {t0} -> {t1}", subtitle=f"{len(rows)} runs",
                       cols=cols, rows=data)


# ============================================================================ AUTOTRADE
def autotrade(strategy_file: str, *, mode: str | None = None, instrument: str | None = None,
              confirm: bool = True, overrides: dict | None = None):
    """Run a strategy file in sim / paper / live mode for today's session."""
    path = resolve(strategy_file)
    spec = load_spec(path, overrides)
    mode = (mode or spec.live.get("mode", "paper")).lower()
    if mode not in ("sim", "paper", "live"):
        raise SystemExit("mode must be sim, paper or live")
    if instrument:
        inst = instrument.upper()
    elif len(spec.instruments) == 1:
        inst = spec.instruments[0]
    else:
        raise SystemExit(f"{path.name} lists {spec.instruments} - pick one with --instrument (one per window)")

    from core.clock import IST, Clock, SimClock
    today = dt.datetime.now(IST).date()
    Path("logs").mkdir(exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)-7s %(name)-9s %(message)s", "%H:%M:%S")
    root = logging.getLogger()
    root.handlers.clear()
    root.setLevel(logging.INFO)
    fh = logging.FileHandler(Path("logs") / f"{today}_{mode}_{path.stem}_{inst}.log", encoding="utf-8")
    fh.setFormatter(fmt)
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    root.addHandler(fh)
    root.addHandler(sh)
    print(spec.summary())
    log.info("autotrade %s mode for %s", mode, inst)

    info = spec.instrument(inst)
    if mode == "sim":
        from broker.paper_broker import PaperBroker
        from broker.sim_market import SimMarket
        clock = SimClock(dt.datetime.combine(today, dt.time(9, 15), tzinfo=IST))
        start_px = 25000.0
        hist = None
        if not spec.is_straddle:
            from backtest.bars import SyntheticBars
            hist = SyntheticBars(seed=7, start_px=start_px)
            last = hist.bars(info["breeze"], "5m", today - dt.timedelta(days=10), today - dt.timedelta(days=1))
            start_px = last[-1].c if last else start_px
        broker = PaperBroker(SimMarket(clock, start_spot=start_px, seed=7), 0.5)
    else:
        clock = Clock()
        real = _breeze()
        if mode == "paper":
            from broker.paper_broker import PaperBroker
            broker = PaperBroker(real, float(spec.live.get("paper_slippage_pct", 0.5)))
        else:
            if confirm:
                print(f"\nLIVE MODE - real orders: {inst}, {spec.lots} lot(s) x {info['lot']}")
                if input("Type LIVE to send real orders: ").strip() != "LIVE":
                    raise SystemExit("aborted")
            broker = real
        if not spec.is_straddle:
            from backtest.bars import BreezeBars
            hist = BreezeBars(real, _history_dir())

    state_root = Path(settings.STATE_DIR) / mode
    if spec.is_straddle:
        from core.engine import Engine
        from core.position import StateStore
        from strategies.option_straddle import OptionStraddle
        cfg = _engine_cfg(spec, mode)
        strat = OptionStraddle(spec, inst)
        store = StateStore(str(state_root), strat.name)
        if mode == "sim":
            for f in Path(store.dir).glob(f"*_{strat.name}.json"):
                f.unlink()
        log.info("state: %s", Path(store.dir).resolve())
        return Engine(cfg, broker, strat, clock, store).run()

    from core.bar_live import BarLiveEngine
    from strategies.sma_cross import SmaCross
    sig = spec.signal
    strat = SmaCross({"FAST": int(sig["fast"]), "SLOW": int(sig["slow"]), "MA_TYPE": sig.get("ma_type", "sma"),
                      "ALLOW_SHORT": bool(sig.get("allow_short", False))})
    state_file = state_root / f"{path.stem}_{inst}.json"
    if mode == "sim" and state_file.exists():
        state_file.unlink()
    log.info("state: %s", state_file.resolve())
    eng = BarLiveEngine(strategy=strat, underlying=info["breeze"], qty=info["lot"] * spec.lots,
                        timeframe=sig["timeframe"], broker=broker, clock=clock, state_file=state_file,
                        history=hist, history_symbol=info["breeze"],
                        poll_seconds=int(spec.live.get("poll_seconds", 10)),
                        square_off_eod=spec.style == "intraday", kill_file=settings.KILL_FILE,
                        journal=Path("logs") / f"{path.stem}_{inst}_{mode}_trades.csv", mode=mode)
    eng.run()
    return eng.state


# ============================================================================ CLI
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="list strategy files")
    p = sub.add_parser("show", help="validate and describe a strategy file")
    p.add_argument("strategy")
    p = sub.add_parser("backtest", help="backtest a strategy file")
    p.add_argument("strategy")
    p.add_argument("--months", type=int)
    p.add_argument("--from", dest="start")
    p.add_argument("--to", dest="end")
    p.add_argument("--instrument")
    p.add_argument("--set", action="append", metavar="section.key=value")
    p.add_argument("--synthetic", action="store_true", help="offline test data (results mean nothing)")
    p.add_argument("--out", default="backtests")
    p = sub.add_parser("autotrade", help="trade a strategy file (sim / paper / live)")
    p.add_argument("strategy")
    p.add_argument("--mode", choices=["sim", "paper", "live"])
    p.add_argument("--instrument")
    p.add_argument("--set", action="append", metavar="section.key=value")
    p.add_argument("--yes", action="store_true", help="skip the LIVE confirmation")
    a = ap.parse_args()

    overrides = {}
    for it in getattr(a, "set", None) or []:
        k, _, v = it.partition("=")
        overrides[k.strip()] = _value(v.strip())
    try:
        if a.cmd == "list":
            for f in sorted(DEFS.glob("*.toml")):
                try:
                    print(load_spec(f).summary().splitlines()[0], f"   ({f.stem})")
                except SpecError as e:
                    print(f"{f.stem}: INVALID - {e}")
        elif a.cmd == "show":
            s = load_spec(resolve(a.strategy))
            print(s.summary())
            print(f"  backtest: {s.backtest}")
            print(f"  live:     {s.live}")
        elif a.cmd == "backtest":
            backtest(a.strategy, months=a.months, start=a.start, end=a.end, overrides=overrides,
                     instrument=a.instrument, synthetic=a.synthetic, out=a.out)
        else:
            autotrade(a.strategy, mode=a.mode, instrument=a.instrument, confirm=not a.yes, overrides=overrides)
    except SpecError as e:
        raise SystemExit(f"strategy file error: {e}")


if __name__ == "__main__":
    main()
