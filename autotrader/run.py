"""
Auto-trade agent entry point.

    python run.py                       # uses MODE from settings.py (default: paper)
    python run.py --mode sim            # offline test day, runs in seconds
    python run.py --mode sim --drift 4  # sim a trending day (points/min) to see the stop-loss fire
    python run.py --mode live           # real orders — asks you to type LIVE first
"""
from __future__ import annotations

import argparse
import datetime as dt
import logging
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
os.chdir(HERE)  # logs/, state/ and STOP live next to run.py

import envfile  # noqa: E402
envfile.load()                 # autotrader\.env first: its values win over SET / setx
import settings as cfg  # noqa: E402
from broker.paper_broker import PaperBroker  # noqa: E402
from core.clock import IST, Clock, SimClock  # noqa: E402
from core.engine import Engine  # noqa: E402
from core.position import StateStore  # noqa: E402
from strategies import STRATEGIES  # noqa: E402


def setup_logging(mode: str, day: dt.date, quiet: bool = False):
    Path(cfg.LOG_DIR).mkdir(exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)-7s %(name)-9s %(message)s", "%H:%M:%S")
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.handlers.clear()
    fh = logging.FileHandler(Path(cfg.LOG_DIR) / f"{day.isoformat()}_{mode}.log", encoding="utf-8")
    fh.setFormatter(fmt)
    root.addHandler(fh)
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    sh.setLevel(logging.WARNING if quiet else logging.INFO)
    root.addHandler(sh)


def breeze_from_env():
    from broker.breeze_broker import BreezeBroker
    missing = [k for k in ("BREEZE_API_KEY", "BREEZE_API_SECRET", "BREEZE_SESSION_TOKEN") if not os.environ.get(k)]
    if missing:
        sys.exit(f"Missing environment variables: {', '.join(missing)} (see README)")
    return BreezeBroker(os.environ["BREEZE_API_KEY"], os.environ["BREEZE_API_SECRET"],
                        os.environ["BREEZE_SESSION_TOKEN"], cfg.ORDER_FILL_TIMEOUT,
                        getattr(cfg, "API_CALLS_PER_MINUTE", 80), getattr(cfg, "API_CALLS_PER_DAY", 4800))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["sim", "paper", "live"], default=cfg.MODE)
    ap.add_argument("--strategy", choices=list(STRATEGIES), default="short_straddle")
    ap.add_argument("--yes", action="store_true", help="skip the LIVE confirmation prompt")
    ap.add_argument("--seed", type=int, default=None, help="sim: random seed")
    ap.add_argument("--drift", type=float, default=0.0, help="sim: trend in points per minute")
    ap.add_argument("--quiet", action="store_true", help="console shows warnings only")
    args = ap.parse_args()
    cfg.MODE = args.mode

    if args.mode == "sim":
        today = dt.datetime.now(IST).date()
        clock = SimClock(dt.datetime.combine(today, dt.time(9, 15), tzinfo=IST))
        from broker.sim_market import SimMarket
        broker = PaperBroker(SimMarket(clock, seed=args.seed, drift_points=args.drift), cfg.PAPER_SLIPPAGE_PCT)
        state_dir = Path(cfg.STATE_DIR) / "sim"
        # fresh state each sim run
        for f in state_dir.glob("*.json"):
            f.unlink()
    else:
        clock = Clock()
        today = clock.now().date()
        setup_logging(args.mode, today, args.quiet)
        logging.getLogger("run").info("starting %s mode, logging in to Breeze ...", args.mode)
        real = breeze_from_env()
        if args.mode == "paper":
            broker = PaperBroker(real, cfg.PAPER_SLIPPAGE_PCT)
        else:
            if not args.yes:
                print(f"LIVE MODE: {cfg.LOTS} lot(s) x {cfg.LOT_SIZE} {cfg.UNDERLYING}, "
                      f"SL {cfg.SL_PCT}% ({cfg.SL_MODE}), exit {cfg.EXIT_TIME}, "
                      f"hedges {'ON' if cfg.HEDGE_WINGS else 'OFF'}, max loss Rs {cfg.MAX_LOSS_RS}")
                if input("Type LIVE to send real orders: ").strip() != "LIVE":
                    sys.exit("aborted")
            broker = real
        state_dir = Path(cfg.STATE_DIR) / args.mode

    if args.mode == "sim":
        setup_logging(args.mode, today, args.quiet)
    log = logging.getLogger("run")
    log.info("autotrade version %s", getattr(cfg, "VERSION", "old"))
    log.info("mode=%s strategy=%s lots=%d x %d | entry %s exit %s | SL %s%% (%s) | hedges %s | max loss Rs %s",
             args.mode, args.strategy, cfg.LOTS, cfg.LOT_SIZE, cfg.ENTRY_TIME, cfg.EXIT_TIME,
             cfg.SL_PCT, cfg.SL_MODE, "ON" if cfg.HEDGE_WINGS else "OFF", cfg.MAX_LOSS_RS)
    log.info("state dir: %s", Path(state_dir).resolve())
    log.info("log file: %s", (Path(cfg.LOG_DIR) / f"{today.isoformat()}_{args.mode}.log").resolve())
    strategy = STRATEGIES[args.strategy](cfg)
    engine = Engine(cfg, broker, strategy, clock, StateStore(str(state_dir), strategy.name))
    pos = engine.run()
    return 0 if pos.status in ("closed", "skipped") else 1


if __name__ == "__main__":
    sys.exit(main())
