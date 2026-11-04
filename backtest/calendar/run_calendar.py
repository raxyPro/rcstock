"""
Nifty calendar-spread backtester - sell the current-month option, buy the same strike in month+2.

    python run_calendar.py                              NIFTY, 1 Jan 2026 to the last day in tblfo
    python run_calendar.py --symbol BANKNIFTY
    python run_calendar.py --from 2026-03-01 --to 2026-09-30
    python run_calendar.py --set MIN_SCORE=0.4 --set TARGET_PCT=50 --set TYPES=CE
    python run_calendar.py --refresh                    reload from MySQL (otherwise the cache is reused)
    python run_calendar.py --synthetic                  offline self-test on generated data
    python run_calendar.py --no-open                    do not open report.html

Output: backtest\\calendar\\output\\<yyyymmdd_hhmmss>_<symbol>\\
    report.html  summary.txt  trades.csv  daily.csv  iv_history.csv  candidates.csv  events.log  config.json
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys
import webbrowser
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import cal_data  # noqa: E402
import cal_report  # noqa: E402
from cal_config import CalConfig  # noqa: E402
from cal_engine import CalendarBacktest  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description="Calendar-spread backtester (EOD, tblfo)")
    ap.add_argument("--symbol", default="NIFTY")
    ap.add_argument("--from", dest="start", default="", help="first entry check day (default 2026-01-01)")
    ap.add_argument("--to", dest="end", default="", help="last day (default: last day in the data)")
    ap.add_argument("--set", action="append", default=[], metavar="KEY=VALUE", help="override a cal_config setting")
    ap.add_argument("--refresh", action="store_true", help="reload from MySQL, ignore the cache")
    ap.add_argument("--synthetic", action="store_true", help="use generated data (self-test, no DB)")
    ap.add_argument("--out", default=str(HERE / "output"))
    ap.add_argument("--no-open", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args(argv)

    cfg = CalConfig(SYMBOL=a.symbol.upper()).apply(a.set)
    if a.start:
        cfg.START = a.start
    if a.end:
        cfg.END = a.end

    # data from 1 Jan regardless of --from, so RV and IV history warm up before the first check day
    data_from = min(cfg.START, "2026-01-01")
    if a.synthetic:
        df = cal_data.synthetic(cfg.SYMBOL, data_from, cfg.END or "2026-10-31")
        source = "synthetic (self-test)"
    else:
        df = cal_data.load_fo(cfg.SYMBOL, data_from, cfg.END, refresh=a.refresh)
        source = "stockdata.tblfo"
    if df.empty:
        raise SystemExit("No data loaded")

    mkt = cal_data.Market(df, cfg.PRICE_FIELD, cfg.LOT_SIZE)
    lots = sorted(set(mkt.lot.values()))
    print(f"{cfg.SYMBOL}: {len(mkt.days)} days {mkt.days[0]} .. {mkt.days[-1]}, lot size(s) in data {lots}")

    bt = CalendarBacktest(mkt, cfg)
    res = bt.run()
    if not a.quiet:
        for line in res.log:
            if " OPEN " in line or " CLOSE " in line or " REPLACE " in line:
                print(line)

    out = Path(a.out) / f"{dt.datetime.now():%Y%m%d_%H%M%S}_{cfg.SYMBOL.lower()}"
    info = {"from": cfg.START, "to": cfg.END or str(mkt.days[-1]), "source": source}
    st = cal_report.write(out, res, cfg, info)
    print("\n" + (out / "summary.txt").read_text(encoding="utf-8"))
    print(f"\nOutput: {out}")
    if not a.no_open:
        webbrowser.open((out / "report.html").as_uri())
    return st


if __name__ == "__main__":
    main()
