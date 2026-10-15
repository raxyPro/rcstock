"""Single entry point for all Agent jobs.

    runag list                      show all jobs
    runag eod                       run a job
    runag cal-deals --sym NIFTY     extra args are passed through to the script
    runag 1                         old numeric alias (= eod)

Each job runs as its own process from the Agent folder; start/finish/duration
are appended to logs/run_agent.log.
"""
import importlib.util
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

AGENT_DIR = Path(__file__).resolve().parent

# job name: (script, description)
JOBS = {
    # --- ingest: load data into MySQL ---
    "eod":            ("ingest/eod_nse.py",           "Load NSE CM/FO bhavcopy files into MySQL, report missing days"),
    "trade-sync":     ("ingest/trade_book_sync.py",   "Fetch ICICI + Dhan trade books -> ic_all_trade  (args: FROM TO)"),
    "dhan-eod":       ("ingest/dhan_eod.py",          "Download Dhan daily candles, integrity report, upload to tblcm"),
    "dhan-trades":    ("ingest/dhan_trades.py",       "Pull Dhan trade book to CSV"),
    "ic-oc":          ("ingest/ic_option_chain.py",   "Fetch ICICI option chain (next 3 months)"),
    "live-feed":      ("ingest/live_feed.py",         "Live cash / option-chain feed from Breeze + Yahoo"),
    "yahoo-sqlite":   ("ingest/yahoo_sqlite.py",      "Yahoo daily data -> SQLite + price-move summary"),
    "yahoo-db":       ("ingest/yahoo_db.py",          "Yahoo data -> MySQL"),
    "bhav":           ("ingest/bhav.py",              "Save bhav / Yahoo history to disk"),
    "fo-eod-calc":    ("ingest/fo_eod_calc.py",       "F&O EOD calculations"),
    "sort-downloads": ("ingest/download_sort.py",     "Sweep Downloads folder, load FNO trade files, check bhav files"),
    # --- scanners / reports ---
    "cal-deals":      ("scanners/cal_deals.py",       "Rank calendar spread deals"),
    "diagonal-deals": ("scanners/diagonal_deals.py",  "Diagonal spread scanner (see --help)"),
    "cash-fut-deals": ("scanners/cash_fut_deals.py",  "Cash-futures basis deals"),
    "sym-deals":      ("scanners/sym_deals.py",       "Calendar spreads for one symbol (see --help)"),
    "fut-deals":      ("scanners/fut_deals.py",       "Futures deals from option-chain files"),
    "oc-report":      ("scanners/oc_report.py",       "Option chain CSV with OI ranks"),
    "smart-money":    ("scanners/smart_money_report.py", "Nifty smart-money option-chain report"),
    "eod-screens":    ("scanners/eod_screens.py",     "ATH, monthly gains, 20-SMA crossover screens"),
    "one-stock":      ("scanners/one_stock.py",       "Cash / futures / OC analysis for one symbol"),
    "ic-spreads":     ("scanners/ic_live_spreads.py", "Live option chain -> spread ideas"),
    "fo-trade-check": ("scanners/fo_trade_check.py",  "Check a trade against latest F&O close"),
    "nifty-report":   ("scanners/nifty_report.py",    "Nifty JSON -> HTML report"),
    # --- review ---
    "trade-review":   ("review/trade_review.py",      "Trade + position P&L HTML report"),
    "option-review":  ("review/option_review.py",     "Option strategy P&L review (needs agent_op_fetch)"),
    # --- trading ---
    "day-agent":      ("trading/day_agent.py",        "Scheduled day tasks  (arg: dd:mm:yyyy:hh:mm to simulate)"),
    "credit-spread":  ("trading/credit_spread_bot.py", "Opening-range credit spread bot  [PLACES ORDERS]"),
    "iron-condor":    ("trading/iron_condor.py",      "Place iron condor from JSON definition  [PLACES ORDERS]"),
    # --- backtests ---
    "bt-straddle":    ("backtest/straddle_bt.py",     "Nifty straddle backtest grid"),
    "bt-nifty":       ("backtest/nifty_straddle_bt.py", "Nifty straddle backtest (nse_fo.db)"),
    "bt-sma50":       ("backtest/sma50_bt.py",        "50-SMA strategy backtest"),
    "bt-m100":        ("backtest/m100_bt.py",         "M100 history backtest"),
    "bt-sip":         ("backtest/sip_bt.py",          "SIP backtest (see --help)"),
    "bt-csp":         ("backtest/csp_bt.py",          "Cash-secured put backtest -> Excel"),
    # --- web apps ---
    "web-oc":         ("web/oc_viewer/app.py",        "Option chain / EOD viewer (Flask)"),
    "web-bt":         ("web/backtest_viewer.py",      "Backtest results viewer (Flask)"),
    "web-runner":     ("web/runner/run_day.py",       "Day-task file viewer (Flask)"),
    # --- tools ---
    "zip-apps":       ("tools/zip_apps.py",           "Zip each Flask app folder (see --help)"),
}
ALIASES = {"1": "eod"}
CONFIRM = {"credit-spread", "iron-condor"}


def show_list():
    print(f"\n{'job':16} script / description\n" + "-" * 78)
    for name, (script, desc) in JOBS.items():
        print(f"{name:16} {desc}\n{'':16} {script}")
    print("\nUsage: runag <job> [args...]")


def main(argv):
    if not argv or argv[0] in ("list", "-h", "--help"):
        show_list(); return 0
    name = ALIASES.get(argv[0], argv[0])
    if name not in JOBS:
        print(f"Unknown job '{argv[0]}'."); show_list(); return 2
    if name in CONFIRM and "--yes" not in argv:
        if input(f"'{name}' places live orders. Type YES to continue: ").strip() != "YES":
            print("Cancelled."); return 1
    args = [a for a in argv[1:] if a != "--yes"]
    script = AGENT_DIR / JOBS[name][0]
    t0 = time.time()
    print(f"Running {name}: {script.relative_to(AGENT_DIR)} {' '.join(args)}")
    missing = [m for m in ("mysql.connector", "pandas", "sqlalchemy") if importlib.util.find_spec(m.split(".")[0]) is None
               or (m == "mysql.connector" and importlib.util.find_spec("mysql.connector") is None)]
    if missing:
        print(f"Python at {sys.executable} is missing: {', '.join(missing)}")
        print(f'Install with:  "{sys.executable}" -m pip install -r "{AGENT_DIR / "requirements.txt"}"')
        return 3
    rc = subprocess.call([sys.executable, str(script), *args], cwd=str(AGENT_DIR))
    secs = time.time() - t0
    (AGENT_DIR / "logs").mkdir(exist_ok=True)
    with open(AGENT_DIR / "logs" / "run_agent.log", "a", encoding="utf-8") as fh:
        fh.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}  {name:16} rc={rc}  {secs:7.1f}s  {' '.join(args)}\n")
    print(f"{name} finished rc={rc} in {secs:.1f}s")
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
