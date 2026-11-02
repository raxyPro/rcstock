"""Shared runner for test_api_breeze.py / test_api_dhan.py / test_api_zerodha.py.

Each test file passes a list of read-only checks; this runner adds the server checks
(health, auth, profiles, functions) and the safety checks (GET on a trade call -> 405,
trade call on a profile with trading off -> 403, unknown function -> 404). It NEVER places orders.
"""
import argparse
import sys
import time
from datetime import date, timedelta

import pandas as pd

from broker_api import DEFAULT_PORTS, BrokerClient

pd.set_option("display.width", 160)
pd.set_option("display.max_columns", 12)


class Runner:
    def __init__(self, client, show=True):
        self.c = client
        self.show = show
        self.results = []
        self.ctx = {}

    def check(self, label, fn, describe=None):
        t0 = time.time()
        try:
            r = fn(self.c, self.ctx)
            secs = time.time() - t0
            info = describe(r, self.ctx) if describe else summary(r)
            print(f"  [PASS] {label:<34} {info}  ({secs:.2f}s)")
            if self.show and isinstance(r, pd.DataFrame) and len(r):
                print("         " + r.head(3).to_string(max_colwidth=18).replace("\n", "\n         "))
            self.results.append((label, True))
            return r
        except Exception as e:
            print(f"  [FAIL] {label:<34} {type(e).__name__}: {str(e)[:200]}  ({time.time() - t0:.2f}s)")
            self.results.append((label, False))
            return None

    def expect(self, label, method, path, code, params=None, body=None, auth=True):
        got, out = self.c.request(method, path, params, body, auth=auth)
        ok = got == code
        print(f"  [{'PASS' if ok else 'FAIL'}] {label:<34} HTTP {got} (expected {code})"
              f"  {str(out.get('msg', ''))[:90]}")
        self.results.append((label, ok))

    def skip(self, label, why):
        print(f"  [SKIP] {label:<34} {why}")


def summary(r):
    if isinstance(r, pd.DataFrame):
        return f"{len(r)} rows x {len(r.columns)} cols"
    if isinstance(r, dict):
        keys = list(r)[:6]
        return "{" + ", ".join(f"{k}={str(r[k])[:20]}" for k in keys) + (", ..." if len(r) > 6 else "") + "}"
    if isinstance(r, list):
        return f"list[{len(r)}] {str(r[:4])[:80]}"
    return str(r)[:100]


def days_ago(n):
    return (date.today() - timedelta(days=n)).strftime("%Y-%m-%d")


def today():
    return date.today().strftime("%Y-%m-%d")


def main(broker, default_profile, checks, read_fn, trade_fn="place_order"):
    ap = argparse.ArgumentParser(description=f"Test the {broker} REST API (read-only calls, no orders)")
    ap.add_argument("--url", default=f"http://127.0.0.1:{DEFAULT_PORTS[broker]}")
    ap.add_argument("--profile", default=default_profile)
    ap.add_argument("--token", default=None, help="API key (default: from .env)")
    ap.add_argument("--quiet", action="store_true", help="do not print data previews")
    a = ap.parse_args()

    c = BrokerClient(a.url, broker, a.profile, a.token)
    run = Runner(c, show=not a.quiet)
    print(f"\n=== {broker} API test   {a.url}   profile={a.profile}\n")

    print("-- server")
    code, out = c.request("GET", "/health", auth=False)
    if code != 200:
        print(f"  [FAIL] health  HTTP {code} - is api_{broker}.bat running on {a.url}?")
        return 2
    print(f"  [PASS] {'health':<34} {out.get('service')} {out.get('time')}")
    run.expect("no API key -> 401", "GET", f"/{broker}/profiles", 401, auth=False)
    profiles = run.check("profiles", lambda c, x: c.profiles(),
                         lambda r, x: ", ".join(f"{p}({'ok' if v else 'no session'})"
                                                for p, v in zip(r["profile"], r["session_valid"])))
    run.check("functions", lambda c, x: c.functions(),
              lambda r, x: f"{len(r)} calls ({sum(f['kind'] == 'trade' for f in r)} trade)")

    print(f"\n-- read calls ({a.profile})")
    for label, fn, *desc in checks:
        run.check(label, fn, desc[0] if desc else None)

    print("\n-- safety (no orders are sent)")
    if trade_fn:
        run.expect(f"GET {trade_fn} -> 405", "GET", f"/{broker}/{a.profile}/{trade_fn}", 405)
    run.expect("unknown function -> 404", "GET", f"/{broker}/{a.profile}/no_such_call", 404)
    run.expect("unknown profile -> 404", "GET", f"/{broker}/no-such-profile/{read_fn}", 404)
    off = []
    if isinstance(profiles, pd.DataFrame) and len(profiles):
        off = list(profiles.loc[~profiles["allow_trading"].astype(bool), "profile"])
    if not trade_fn:
        run.skip("trading-disabled -> 403", f"{broker} has no trade calls")
    elif off:
        run.expect(f"POST {trade_fn} on {off[0]} -> 403", "POST", f"/{broker}/{off[0]}/{trade_fn}", 403, body={})
    else:
        run.skip("trading-disabled -> 403", "every profile has allow_trading=true; not tested")

    passed = sum(ok for _, ok in run.results)
    failed = [l for l, ok in run.results if not ok]
    print(f"\nRESULT: {passed}/{len(run.results)} passed" + (f"   FAILED: {', '.join(failed)}" if failed else ""))
    return 0 if not failed else 2


if __name__ == "__main__":
    print("Run test_api_breeze.py, test_api_dhan.py or test_api_zerodha.py")
    sys.exit(1)
