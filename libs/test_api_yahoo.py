"""Test the Yahoo Finance REST API with real calls (read-only, no login).

    1. api_yahoo.bat             (leave running)
    2. python test_api_yahoo.py [--url http://127.0.0.1:5058] [--quiet]
"""
import sys

from api_test_base import days_ago, main, today


def first_expiry(r, ctx):
    ctx["exp"] = r[0] if r else None
    return f"{len(r)} expiries, nearest={ctx['exp']}"


def show_fund(r, x):
    keys = ("name", "sector", "price", "pe", "pb", "roe", "op_margin", "rev_growth", "de_ratio", "div_yield")
    return ", ".join(f"{k}={r.get(k)}" for k in keys)


CHECKS = [
    # prices
    ("quotes NIFTY,RELIANCE,TCS", lambda c, x: c.quotes(symbols="NIFTY,RELIANCE,TCS")),
    ("history RELIANCE 1mo", lambda c, x: c.history(symbol="RELIANCE", period="1mo")),
    ("prices TCS 300d + indicators", lambda c, x: c.prices(symbol="TCS", start=days_ago(300), end=today(),
                                                         indicators=1)),
    ("download TCS,INFY 5d", lambda c, x: c.download(symbols="TCS,INFY", period="5d")),
    ("fast_info INFY", lambda c, x: c.fast_info(symbol="INFY"),
     lambda r, x: f"last={r.get('lastPrice')} mcap={r.get('marketCap')}"),
    ("dividends ITC", lambda c, x: c.dividends(symbol="ITC")),
    # fundamentals
    ("fundamentals RELIANCE", lambda c, x: c.fundamentals(symbol="RELIANCE"), show_fund),
    ("info HDFCBANK", lambda c, x: c.info(symbol="HDFCBANK"), lambda r, x: f"{len(r)} fields, name={r.get('longName')}"),
    ("financials INFY all yearly", lambda c, x: c.financials(symbol="INFY", statement="all", freq="yearly")),
    ("income_stmt TCS quarterly", lambda c, x: c.income_stmt(symbol="TCS", freq="quarterly")),
    ("balance_sheet TCS yearly", lambda c, x: c.balance_sheet(symbol="TCS", freq="yearly")),
    ("cash_flow TCS yearly", lambda c, x: c.cash_flow(symbol="TCS", freq="yearly")),
    ("compare TCS,INFY,WIPRO", lambda c, x: c.compare(symbols="TCS,INFY,WIPRO")),
    # earnings / analysts / ownership
    ("calendar INFY", lambda c, x: c.calendar(symbol="INFY")),
    ("earnings_dates INFY", lambda c, x: c.earnings_dates(symbol="INFY", limit=8)),
    ("analyst_price_targets INFY", lambda c, x: c.analyst_price_targets(symbol="INFY")),
    ("recommendations INFY", lambda c, x: c.recommendations(symbol="INFY")),
    ("major_holders RELIANCE", lambda c, x: c.major_holders(symbol="RELIANCE")),
    ("institutional_holders AAPL (US)", lambda c, x: c.institutional_holders(symbol="AAPL", exchange="US")),
    # options / news / market
    ("options AAPL (US)", lambda c, x: c.options(symbol="AAPL", exchange="US"), first_expiry),
    ("option_chain AAPL nearest", lambda c, x: c.option_chain(symbol="AAPL", exchange="US", date=x["exp"])),
    ("news RELIANCE", lambda c, x: c.news(symbol="RELIANCE", count=5)),
    ("search 'tata motors'", lambda c, x: c.search(query="tata motors")),
]

if __name__ == "__main__":
    sys.exit(main("yahoo", "yahoo", CHECKS, read_fn="fundamentals", trade_fn=None))
