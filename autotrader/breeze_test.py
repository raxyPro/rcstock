"""
Breeze quote + order test, separate from the trading agent.

    python breeze_test.py quote            # quotes only - no orders (default)
    python breeze_test.py quote --n 30     # 30 quote calls, reports blank/failed replies
    python breeze_test.py order            # BUY the test contract, then SELL it back (real orders!)

Uses the same BREEZE_API_KEY / BREEZE_API_SECRET / BREEZE_SESSION_TOKEN variables as run.py.
"""
# ============================================================== TEST CONTRACT - edit here
TEST_EXPIRY = "2026-10-19"     # YYYY-MM-DD
TEST_STRIKE = 23500            # choose an OTM strike
TEST_RIGHT = "call"            # "call" or "put"
TEST_LOTS = 1
LOT_SIZE = 65
# ==========================================================================================

import argparse
import datetime as dt
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import envfile  # noqa: E402
envfile.load()                 # autotrader\.env first: its values win over SET / setx
from broker.base import BrokerError, Contract, OrderError  # noqa: E402
from broker.breeze_broker import LIMITER, BreezeBroker, last_http  # noqa: E402

CONTRACT = Contract("NIFTY", dt.date.fromisoformat(TEST_EXPIRY), TEST_STRIKE, TEST_RIGHT)
QTY = TEST_LOTS * LOT_SIZE


def connect() -> BreezeBroker:
    missing = [k for k in ("BREEZE_API_KEY", "BREEZE_API_SECRET", "BREEZE_SESSION_TOKEN") if not os.environ.get(k)]
    if missing:
        sys.exit(f"Missing environment variables: {', '.join(missing)}")
    print("Logging in to Breeze ...")
    return BreezeBroker(os.environ["BREEZE_API_KEY"], os.environ["BREEZE_API_SECRET"],
                        os.environ["BREEZE_SESSION_TOKEN"], fill_timeout=30)


def raw_quote(b: BreezeBroker) -> dict:
    """Full Breeze quote row (bid/ask/OI), retried like the agent does."""
    return b._retry(lambda: _raw_quote_once(b), "raw quote")


def _raw_quote_once(b: BreezeBroker) -> dict:
    resp = b.b.get_quotes(stock_code="NIFTY", exchange_code="NFO",
                          expiry_date=f"{TEST_EXPIRY}T06:00:00.000Z", product_type="options",
                          right=TEST_RIGHT, strike_price=str(TEST_STRIKE))
    if not isinstance(resp, dict) or resp.get("Status") != 200 or not resp.get("Success"):
        raise BrokerError(f"bad reply: {resp}")
    return resp["Success"][0]


# ------------------------------------------------------------------ quote test
def quote_test(b: BreezeBroker, n: int, gap: float):
    try:
        print(f"\nSpot NIFTY: {b.spot('NIFTY')}")
    except BrokerError as e:
        print(f"\nSpot failed: {e}")
    print(f"Test contract: {CONTRACT.label}\n")

    try:
        row = raw_quote(b)
    except BrokerError as e:
        row = {}
        print(f"Full quote failed after retries: {e}\n")
    keep = ("ltp", "best_bid_price", "best_offer_price", "open", "high", "low",
            "total_quantity_traded", "open_interest", "ltt")
    print("Full quote:")
    print(json.dumps({k: row.get(k) for k in keep if k in row}, indent=2))

    print(f"\nReliability: {n} single calls (no retry), {gap}s apart")
    ok = fail = 0
    times = []
    for i in range(1, n + 1):
        t0 = time.perf_counter()
        try:
            ltp = b._option_ltp(CONTRACT)
            ms = (time.perf_counter() - t0) * 1000
            times.append(ms)
            ok += 1
            print(f"  {i:3d}  ok    ltp {ltp:>8.2f}   {ms:6.0f} ms")
        except BrokerError as e:
            fail += 1
            ms = (time.perf_counter() - t0) * 1000
            print(f"  {i:3d}  FAIL  {ms:6.0f} ms  {last_http()}")
        time.sleep(gap)
    avg = sum(times) / len(times) if times else 0
    print(f"\nResult: {ok} ok, {fail} failed ({fail / n:.0%}), avg {avg:.0f} ms")
    print(f"API calls this run: {LIMITER.today}")


# ------------------------------------------------------------------ order test
def order_test(b: BreezeBroker):
    ltp = b.option_ltp(CONTRACT)
    print(f"\nORDER TEST - REAL ORDERS")
    print(f"  1. BUY  {CONTRACT.label} x {QTY} at market  (LTP now {ltp:.2f}, approx Rs {ltp * QTY:,.0f})")
    print(f"  2. SELL {CONTRACT.label} x {QTY} at market  (squares it off)")
    print("  Cost is roughly the bid/ask spread plus charges.")
    if input("\nType ORDER to place these two orders: ").strip() != "ORDER":
        sys.exit("aborted - no orders placed")

    try:
        buy = b.buy(CONTRACT, QTY, "test")
    except (BrokerError, OrderError) as e:
        sys.exit(f"\nBUY failed, nothing to square off: {e}")
    print(f"\nBUY  filled: order {buy.order_id} @ {buy.price:.2f}")

    time.sleep(2)
    for attempt in range(1, 4):
        try:
            sell = b.sell(CONTRACT, QTY, "test")
            print(f"SELL filled: order {sell.order_id} @ {sell.price:.2f}")
            pnl = (sell.price - buy.price) * QTY
            print(f"\nRound trip P&L before charges: Rs {pnl:,.2f}")
            print("Check both orders in the ICICI Direct order book.")
            return
        except (BrokerError, OrderError) as e:
            print(f"SELL attempt {attempt} failed: {e}")
            time.sleep(3)
    print(f"\n!!! SELL FAILED - you are LONG {QTY} {CONTRACT.label}. Square it off in ICICI Direct now.")
    sys.exit(1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("test", nargs="?", choices=["quote", "order"], default="quote")
    ap.add_argument("--n", type=int, default=5, help="quote test: number of calls")
    ap.add_argument("--gap", type=float, default=1.0, help="quote test: seconds between calls")
    args = ap.parse_args()

    b = connect()
    if args.test == "quote":
        quote_test(b, args.n, args.gap)
    else:
        order_test(b)


if __name__ == "__main__":
    main()
