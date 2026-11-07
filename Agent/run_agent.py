"""Single entry point for all Agent jobs.

    runag list                      show all jobs
    runag eod                       run a job
    runag sym-deals --sym NIFTY     extra args are passed through to the script
    runag 1                         old numeric alias (= eod)
    runag cash_fut_deals.py         script file names work too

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
    "eod":            ("ingest/eod_nse.py",           "NSE CM/FO bhavcopies -> MySQL, missing days; index lists (market universe); Yahoo daily: key indices + Nifty 50/500 -> tblyahoo"),
    "trade-sync":     ("ingest/trade_book_sync.py",   "Fetch ICICI + Dhan trade books -> ic_all_trade  (args: FROM TO)"),
    "dhan-eod":       ("ingest/dhan_eod.py",          "Download Dhan daily candles, integrity report, upload to tblcm"),
    "dhan-trades":    ("ingest/dhan_trades.py",       "Pull Dhan trade book to CSV"),
    "ic-oc":          ("ingest/ic_option_chain.py",   "Fetch ICICI option chain (next 3 months)"),
    "ic-intraday":    ("ingest/ic_intraday.py",       "Breeze 1/5-min candles for Nifty 50 stocks + indices -> stockdata.tblcm_min; builds 15/30/60/240; delta + split check"),
    "live-feed":      ("ingest/live_feed.py",         "Live cash / option-chain feed from Breeze + Yahoo"),
    "yahoo-sqlite":   ("ingest/yahoo_sqlite.py",      "Yahoo daily data -> SQLite + price-move summary"),
    "yahoo-db":       ("ingest/yahoo_db.py",          "Yahoo data -> MySQL"),
    "bhav":           ("ingest/bhav.py",              "Save bhav / Yahoo history to disk"),
    "fo-eod-calc":    ("ingest/fo_eod_calc.py",       "F&O EOD calculations"),
    "sort-downloads": ("ingest/download_sort.py",     "Sweep Downloads folder, load FNO trade files, check bhav files"),
    # --- deals: F&O spread / basis deal finders (deals/) ---
    "cal-deals":      ("deals/cal_deals.py",          "Calendar spreads, all symbols -> HTML report (see --help)"),
    "diagonal-deals": ("deals/diagonal_deals.py",     "ATM same-strike spreads, all symbols -> HTML + rctemp.fo_deals_spread"),
    "cash-fut-deals": ("deals/cash_fut_deals.py",     "Buy cash / sell future basis deals -> HTML report"),
    "sym-deals":      ("deals/sym_deals.py",          "Calendar spreads for one symbol, e.g. sym-deals HAL -> HTML"),
    "opt-deals":      ("deals/opt_deals.py",          "Top option SELL (premium/day, n% OTM) and BUY (cheapest near spot) -> HTML"),
    "straddle-deals": ("deals/straddle_deals.py",     "Long straddles (buy ATM CE + PE): top 10 cheapest + every F&O stock -> HTML"),
    "fut-opt-deals":  ("deals/fut_opt_deals.py",      "Future + CE/PE hedge, top BUY/SELL by cheapest hedge -> HTML"),
    "fut-deals":      ("deals/fut_deals.py",          "Fetch ICICI live option chains to temp/ic (see --help)"),
    # --- scanners / reports ---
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
    "bt-sma15":       ("backtest/sma15_bt.py",        "Nifty candle x 50-SMA crossover, long/short 65; --tf 5m/15m/30m/1h/4h/1d -> HTML"),
    "bt-sma50":       ("backtest/sma50_bt.py",        "50-SMA strategy backtest"),
    "bt-m100":        ("backtest/m100_bt.py",         "M100 history backtest"),
    "bt-sip":         ("backtest/sip_bt.py",          "SIP backtest (see --help)"),
    "bt-csp":         ("backtest/csp_bt.py",          "Cash-secured put backtest -> Excel"),
    # --- web apps ---
    "web-oc":         ("web/oc_viewer/app.py",        "Option chain / EOD viewer (Flask)"),
    "web-bt":         ("web/backtest_viewer.py",      "Backtest results viewer (Flask)"),
    "web-runner":     ("web/runner/run_day.py",       "Day-task file viewer (Flask)"),
    # --- tools ---
    "ic-token":       ("tools/ic_token.py",           "Refresh the daily ICICI Breeze session token (runag ic-token <token>)"),
    "zip-apps":       ("tools/zip_apps.py",           "Zip each Flask app folder (see --help)"),
}
ALIASES = {"1": "eod"}
CONFIRM = {"credit-spread", "iron-condor"}


def show_list():
    print(f"\n{'job':16} script / description\n" + "-" * 78)
    for name, (script, desc) in JOBS.items():
        print(f"{name:16} {desc}\n{'':16} {script}")
    print("\nUsage: runag <job> [args...]")


def resolve_job(arg):
    """Accept the job name, an alias, or the script file name in any form:
    cash-fut-deals, cash_fut_deals, cash_fut_deals.py, deals/cash_fut_deals.py, CASH-FUT-DEALS."""
    key = arg.strip().replace("\\", "/").lower()
    if key in ALIASES:
        return ALIASES[key]
    stem = key.rsplit("/", 1)[-1].removesuffix(".py")
    if stem.replace("_", "-") in JOBS:
        return stem.replace("_", "-")
    for name, (script, _) in JOBS.items():          # script file name differs from job name
        if Path(script).stem.lower() == stem:
            return name
    return None


def main(argv):
    if not argv or argv[0] in ("list", "-h", "--help"):
        show_list(); return 0
    name = resolve_job(argv[0])
    if name is None:
        close = [j for j in JOBS if any(w in j for w in argv[0].lower().replace("_", "-").removesuffix(".py").split("-") if len(w) > 2)]
        print(f"Unknown job '{argv[0]}'." + (f"  Did you mean: {', '.join(close[:6])}?" if close else ""))
        print("Run 'runag list' to see all jobs.")
        return 2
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
