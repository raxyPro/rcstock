"""Test the Dhan REST API with real read-only calls (no orders).

    1. login.bat dhan-rax test   (token valid?  if not: login.bat dhan-rax)
    2. api_dhan.bat              (leave running)
    3. python test_api_dhan.py [--profile dhan-rax] [--url http://127.0.0.1:5056] [--quiet]
"""
import sys
import time

from api_test_base import days_ago, main, today


def nearest_expiry(r, ctx):
    ctx["exp"] = r[0]
    return f"{len(r)} expiries, nearest={r[0]}"


def atm(r, ctx):
    spot = r["spot"].dropna().iloc[0]
    row = r.iloc[(r["stk"] - spot).abs().argsort().iloc[0]]
    ctx["cont"] = f"NIFTY|{ctx['exp']}|{row['stk']:g}|Call"
    return f"{len(r)} strikes, spot={spot}, ATM={row['stk']:g} ce_ltp={row.get('ce_last_price')} pe_ltp={row.get('pe_last_price')}"


def chain(c, ctx):
    time.sleep(3)                       # Dhan allows 1 option-chain call every 3 seconds
    return c.chain(symbol="NIFTY", expiry=ctx["exp"])


CHECKS = [
    ("fund_limits", lambda c, x: c.fund_limits(),
     lambda r, x: f"available={r.get('avl_bal')} used={r.get('used')}"),
    ("holdings", lambda c, x: c.holdings()),
    ("positions", lambda c, x: c.positions()),
    ("order_list", lambda c, x: c.order_list()),
    ("trade_book", lambda c, x: c.trade_book()),
    ("trade_history 30 days (page 0)", lambda c, x: c.trade_history(from_date=days_ago(30), to_date=today(),
                                                                       page_number=0)),
    ("ledger 30 days", lambda c, x: c.ledger(from_date=days_ago(30), to_date=today())),
    ("ltp NIFTY + RELIANCE", lambda c, x: c.ltp(securities={"IDX_I": [13], "NSE_EQ": [2885]})),
    ("ohlc NIFTY + RELIANCE", lambda c, x: c.ohlc(securities={"IDX_I": [13], "NSE_EQ": [2885]})),
    ("security_id RELIANCE", lambda c, x: c.security_id(item="RELIANCE"), lambda r, x: str(r)),
    ("equity_quote RELIANCE", lambda c, x: c.equity_quote(sym="RELIANCE"),
     lambda r, x: f"ltp={r['ltp'].iloc[0]} bid={r['bbp'].iloc[0]} ask={r['bop'].iloc[0]}"),
    ("history RELIANCE day 30d", lambda c, x: c.history(symbol="RELIANCE", from_date=days_ago(30), to_date=today())),
    ("expiries NIFTY", lambda c, x: c.expiries(symbol="NIFTY"), nearest_expiry),
    ("chain NIFTY nearest expiry", chain, atm),
    ("contract_quote (ATM call)", lambda c, x: c.contract_quote(cont=x["cont"]),
     lambda r, x: f"{x['cont']}  ltp={r['ltp'].iloc[0]} bid={r['bbp'].iloc[0]} ask={r['bop'].iloc[0]}"),
]

if __name__ == "__main__":
    sys.exit(main("dhan", "dhan-rax", CHECKS, read_fn="fund_limits"))
