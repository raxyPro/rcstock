"""Test the Breeze REST API with real read-only calls (no orders).

    1. login.bat ic-rax          (once a day)
    2. api_breeze.bat            (leave running)
    3. python test_api_breeze.py [--profile ic-rax] [--url http://127.0.0.1:5055] [--quiet]
"""
import sys
from datetime import date, timedelta

from api_test_base import days_ago, main, today


def next_tuesday():
    d = date.today()
    return (d + timedelta(days=(1 - d.weekday()) % 7)).strftime("%Y-%m-%d")   # NIFTY weekly expiry


def atm_cont(r, ctx):
    """Keep the strike nearest to spot for the contract_quote check."""
    spot = r["spot_price"].dropna().iloc[0] if "spot_price" in r and r["spot_price"].notna().any() else r["stk"].median()
    row = r.iloc[(r["stk"] - spot).abs().argsort().iloc[0]]
    ctx["cont"] = row["cont"]
    return f"{len(r)} strikes, spot={spot}, ATM={row['stk']}"


CHECKS = [
    ("customer_details", lambda c, x: c.customer_details(),
     lambda r, x: f"user={r.get('idirect_userid')} name={r.get('idirect_user_name')}"),
    ("funds", lambda c, x: c.funds(), lambda r, x: f"bank balance={r.get('total_bank_balance')}"),
    ("demat_holdings", lambda c, x: c.demat_holdings()),
    ("portfolio_positions", lambda c, x: c.portfolio_positions()),
    ("order_list NFO today", lambda c, x: c.order_list(exchange_code="NFO", from_date=today(), to_date=today())),
    ("trade_list NFO 30 days", lambda c, x: c.trade_list(from_date=days_ago(30), to_date=today(), exchange_code="NFO")),
    ("cash_quote NIFTY", lambda c, x: c.cash_quote(sym="NIFTY"),
     lambda r, x: f"ltp={r['ltp'].iloc[0] if len(r) else '?'}"),
    ("historical RELIND 1day 30d", lambda c, x: c.historical(interval="1day", from_date=days_ago(30), to_date=today(),
                                                             stock_code="RELIND", exchange_code="NSE",
                                                             product_type="cash")),
    (f"option_chain NIFTY call {next_tuesday()}",
     lambda c, x: c.option_chain(stock_code="NIFTY", exchange_code="NFO", product_type="options",
                                 expiry_date=next_tuesday(), right="call"), atm_cont),
    ("contract_quote (ATM call)", lambda c, x: c.contract_quote(cont=x["cont"]),
     lambda r, x: f"{x['cont']}  ltp={r['ltp'].iloc[0]} bid={r['bbp'].iloc[0]} ask={r['bop'].iloc[0]}"),
]

if __name__ == "__main__":
    sys.exit(main("breeze", "ic-rax", CHECKS, read_fn="funds"))
