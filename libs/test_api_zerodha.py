"""Test the Zerodha REST API with real read-only calls (no orders).

    1. login.bat zerodha-rax     (once a day; or `market login` - the token is shared)
    2. api_zerodha.bat           (leave running)
    3. python test_api_zerodha.py [--profile zerodha-rax] [--url http://127.0.0.1:5057] [--quiet]
"""
import sys

from api_test_base import days_ago, main, today


def nearest(r, ctx):
    ctx["fut"] = f"NIFTY|{r[0]}|0|Fut"
    return f"{len(r)} expiries, nearest={r[0]}"


CHECKS = [
    ("user_profile", lambda c, x: c.user_profile(), lambda r, x: f"user={r.get('user_id')} name={r.get('user_name')}"),
    ("margins equity", lambda c, x: c.margins(segment="equity"),
     lambda r, x: f"net={r.get('net')} cash={(r.get('available') or {}).get('live_balance')}"),
    ("holdings", lambda c, x: c.holdings()),
    ("positions (net)", lambda c, x: c.positions()),
    ("orders", lambda c, x: c.orders()),
    ("trades", lambda c, x: c.trades()),
    ("ltp NIFTY 50 + RELIANCE", lambda c, x: c.ltp(instruments="NSE:NIFTY 50,NSE:RELIANCE")),
    ("ohlc NIFTY 50 + RELIANCE", lambda c, x: c.ohlc(instruments="NSE:NIFTY 50,NSE:RELIANCE")),
    ("equity_quote RELIANCE", lambda c, x: c.equity_quote(sym="RELIANCE"),
     lambda r, x: f"ltp={r['ltp'].iloc[0]} bid={r['bbp'].iloc[0]} ask={r['bop'].iloc[0]}"),
    ("history RELIANCE day 30d", lambda c, x: c.history(symbol="RELIANCE", from_date=days_ago(30), to_date=today())),
    ("expiries NIFTY futures", lambda c, x: c.expiries(symbol="NIFTY"), nearest),
    ("instrument NIFTY near future", lambda c, x: c.instrument(item=x["fut"]), lambda r, x: str(r)),
    ("contract_quote NIFTY future", lambda c, x: c.contract_quote(cont=x["fut"]),
     lambda r, x: f"{x['fut']}  ltp={r['ltp'].iloc[0]} oi={r['oi'].iloc[0] if 'oi' in r else '?'}"),
]

if __name__ == "__main__":
    sys.exit(main("zerodha", "zerodha-rax", CHECKS, read_fn="user_profile"))
