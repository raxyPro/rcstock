# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------
"""
Download live ICICI (Breeze) option chains for the next monthly expiries and
save them to temp/ic/ for the other deal / review scripts. Expiries come from
tblfo, so nothing needs editing each month.

    runag fut-deals                          Bank Nifty + stock list (default)
    runag fut-deals --nifty                  Nifty futures + option chains (3 months + 2 quarterlies)
    runag fut-deals --open-pos               ICICI open positions CSV
    runag fut-deals --stocks --syms RELIND,TCS
    runag fut-deals --all --months 2

Symbols are ICICI stock codes (RELIND = Reliance, HDFBAN = HDFC Bank, CNXBAN = Bank Nifty).
"""
import argparse
from datetime import datetime
from pathlib import Path

import pandas as pd
import srv_config as ac
import srv_mysql as sdata

try:
    import srv_ic_trade as st          # opens the Breeze session on import
except PermissionError as e:           # ic.config token is from an earlier day
    raise SystemExit(f"ICICI Breeze session has expired.\n  {e}\n"
                     "  Refresh it with:  runag ic-token <today's apisession token>")

import dealkit as dk

STOCKS = ["RAIVIK", "RELIND", "LIC", "HDFBAN", "HINAER", "DIXTEC", "ORAFIN",
          "TCS", "INFTEC", "WIPRO", "HCLTEC", "INDHO"]
OUT = Path(ac.temp_dir) / "ic"


def ic_date(d):
    return pd.Timestamp(d).strftime("%d-%b-%Y")       # Breeze format, e.g. 27-Oct-2026


def monthly_expiries(engine, n):
    return [ic_date(e) for e in dk.futures_expiries(engine, dk.latest_date(engine), n=n)]


def nifty_quarterlies(engine, after, n=2):
    """Next quarter-end monthly NIFTY option expiries (Mar/Jun/Sep/Dec) after the monthly list."""
    tdt = dk.latest_date(engine)
    e = dk.q(engine, """SELECT DISTINCT expdt FROM tblfo
                        WHERE sym='NIFTY' AND dt=%(d)s AND opt IN ('CE','PE') AND expdt > %(d)s""", d=tdt)["expdt"]
    e = pd.to_datetime(e)
    monthly = e.groupby(e.dt.to_period("M")).max()                 # last expiry in each month
    q = [d for d in monthly if d.month in (3, 6, 9, 12) and ic_date(d) not in after]
    return [ic_date(d) for d in sorted(q)[:n]]


def step(label, fn):
    t0 = datetime.now()
    try:
        fn()
        print(f"  {label:<28} done  {(datetime.now() - t0).total_seconds():5.1f}s")
    except Exception as e:
        print(f"  {label:<28} FAILED: {e}")


def parse_args():
    p = argparse.ArgumentParser(description="Download ICICI live option chains to temp/ic")
    p.add_argument("--open-pos", action="store_true", help="ICICI open positions CSV")
    p.add_argument("--nifty", action="store_true", help="Nifty futures + option chains")
    p.add_argument("--banknifty", action="store_true", help="Bank Nifty option chains")
    p.add_argument("--stocks", action="store_true", help="Stock option chains")
    p.add_argument("--all", action="store_true", help="All of the above")
    p.add_argument("--syms", help="Comma-separated ICICI stock codes (default: built-in list)")
    p.add_argument("--months", type=int, default=3, help="Monthly expiries to fetch (default 3)")
    a = p.parse_args()
    if a.all:
        a.open_pos = a.nifty = a.banknifty = a.stocks = True
    if not (a.open_pos or a.nifty or a.banknifty or a.stocks):
        a.banknifty = a.stocks = True                            # previous default
    return a


def main():
    a = parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    engine = sdata.getEngine()
    months = monthly_expiries(engine, a.months)
    print(f"ICICI option chains -> {OUT}")
    print(f"  Expiries: {', '.join(months)}")

    if a.open_pos:
        step("Open positions", st.getOpenPosCSV)

    if a.nifty:
        nifty_exp = months + nifty_quarterlies(engine, months)
        def nifty():
            path = OUT / "NIFTY_all_months-option-chain.txt"
            fut = st.getFutLive("NIFTY", months)
            oc = st.getOCLive("NIFTY", nifty_exp)
            path.write_text(fut.to_string(index=False) + "\n\n" + oc.to_string(index=False), encoding="utf-8")
        step(f"NIFTY ({len(nifty_exp)} expiries)", nifty)

    if a.banknifty:
        step("CNXBAN (Bank Nifty)", lambda: st.getOCLive("CNXBAN", months)
             .to_csv(OUT / "CNXBAN_next_3_months-option-chain.csv", index=False))

    if a.stocks:
        for sym in (dk.parse_syms(a.syms) or STOCKS):
            step(sym, lambda s=sym: st.getOCLive(s, months)
                 .to_csv(OUT / f"{s}_next_3_months-option-chain.csv", index=False))


if __name__ == "__main__":
    main()
