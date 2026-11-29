"""
Troubleshooting: buy BSE shares on one ICICI account and show exactly what is sent and what ICICI answers.

    cd C:\\Users\\Hp\\Dropbox\\AppDev\\rcstock\\libs
    python breeze_buy_test.py                          ic-llp, 1 share BSE, NSE, MARKET, delivery (cash)
    python breeze_buy_test.py --limit 3949.10          a LIMIT order at that price instead
    python breeze_buy_test.py --product margin         intraday instead of delivery
    python breeze_buy_test.py --exchange BSE           on the BSE exchange
    python breeze_buy_test.py --profile ic-rax         another account
    python breeze_buy_test.py --check                  only the checks (login, funds, quote) - no order

Log in first (once a day):  login.bat ic-llp
It asks you to type YES before the order is sent. Keys and tokens are never printed.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

LIBS = Path(__file__).resolve().parent                # this file lives in rcstock\\libs
sys.path.insert(0, str(LIBS))


def show(title, data):
    print(f"\n--- {title}")
    print(json.dumps(data, indent=2, default=str))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", default="ic-llp")
    ap.add_argument("--stock", default="BSE", help="ICICI stock code (BSE Ltd = BSE)")
    ap.add_argument("--qty", type=int, default=1)
    ap.add_argument("--exchange", default="NSE", choices=["NSE", "BSE"])
    ap.add_argument("--product", default="cash", choices=["cash", "margin"], help="cash = delivery, margin = intraday")
    ap.add_argument("--limit", type=float, default=None, help="limit price (default: market order)")
    ap.add_argument("--check", action="store_true", help="checks only, no order")
    a = ap.parse_args()

    try:
        import broker_cfg
        import srvBreeze
    except ImportError as e:
        print(f"cannot load the broker library from {LIBS}: {e}")
        return 1

    try:
        prof = broker_cfg.resolve_name(a.profile)
    except Exception as e:  # noqa: BLE001
        print(e)
        return 1
    p = broker_cfg.get_profile(prof, "breeze")
    s = broker_cfg.get_session(prof)
    print(f"profile      : {prof}  ({p.get('name', '')})")
    print(f"allow_trading: {p.get('allow_trading')}  (libs\\broker.config)")
    print(f"login today  : {'yes, ' + s.get('time', '') + ' client ' + str(s.get('client_code', '')) if s else 'NO - run  login.bat ' + prof}")
    if not s:
        return 1
    b = srvBreeze.get_session(prof)                     # the raw BreezeConnect session of this account

    cust = b.get_customer_details(api_session=s["token"])
    c = (cust or {}).get("Success") or {}
    show("customer (status / segments)", {"Status": cust.get("Status"), "Error": cust.get("Error"),
                                          "name": c.get("idirect_user_name"), "userid": c.get("idirect_userid"),
                                          "exg_status": c.get("exg_status"), "segments_allowed": c.get("segments_allowed")})
    f = b.get_funds() or {}
    fs = f.get("Success") or {}
    show("funds", {"Status": f.get("Status"), "Error": f.get("Error"),
                   **{k: v for k, v in fs.items() if k != "bank_account"}})   # bank account number left out

    q = b.get_quotes(stock_code=a.stock, exchange_code=a.exchange, expiry_date="", product_type="cash", right="", strike_price="")
    rows = (q or {}).get("Success") or []
    show(f"quote {a.stock} on {a.exchange}", {"Status": q.get("Status"), "Error": q.get("Error"),
                                              "rows": [{k: r.get(k) for k in ("exchange_code", "stock_code", "ltp", "ltt", "best_bid_price",
                                                                              "best_offer_price", "upper_circuit", "lower_circuit")} for r in rows]})
    if a.check:
        print("\n--check: no order placed.")
        return 0

    order = dict(stock_code=a.stock, exchange_code=a.exchange, product=a.product, action="buy",
                 order_type="limit" if a.limit else "market", stoploss="", quantity=str(a.qty),
                 price=f"{a.limit:.2f}" if a.limit else "", validity="day", validity_date="",
                 disclosed_quantity="0", expiry_date="", right="", strike_price="", user_remark="buytest")
    show("ORDER TO SEND (place_order)", order)
    if input(f"\nThis is a REAL order on {prof}. Type YES to send it: ").strip() != "YES":
        print("not sent.")
        return 0
    r = b.place_order(**order)
    show("ICICI reply to place_order", r)
    oid = ((r or {}).get("Success") or {}).get("order_id")
    if oid:
        time.sleep(2)
        show(f"order detail {oid}", b.get_order_detail(exchange_code=a.exchange, order_id=oid))
    else:
        print("\nNo order id - ICICI rejected it before the exchange. The reply above has the reason.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
