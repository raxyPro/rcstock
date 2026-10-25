# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------
"""
Cash-futures basis deals: buy the stock in cash, sell its future, collect the
premium (future - spot) at expiry. Ranks by spread %, annualised return, OI and
rupee spread per lot. Writes an HTML report + CSV to output/deals/.

    runag cash-fut-deals                         latest day, nearest expiry >= 3 days away
    runag cash-fut-deals --expdt NOV             a specific expiry (month or YYYY-MM-DD)
    runag cash-fut-deals --date 2026-10-16 --min-ann 8
    runag cash-fut-deals --sym RELIANCE,TCS --no-open
"""
import argparse

import numpy as np
import pandas as pd
import srv_mysql as sdata

import dealkit as dk

WEIGHTS = {"spread %": 0.30, "annualised %": 0.30, "OI": 0.20, "spread / lot": 0.20}

COLS = [
    ("sym", "Symbol", None), ("spot", "Spot", 2), ("fut", "Future", 2), ("spread", "Spread", 2),
    ("spread_pct", "Spread %", 2), ("ann_pct", "Annualised %", 1), ("days", "Days", 0), ("lot", "Lot", 0),
    ("spread_lot", "Spread / lot", 0), ("cash_lot", "Cash needed / lot", 0), ("oi", "OI", 0), ("score", "Score", 1),
]
CONSOLE = [("sym", "Symbol"), ("spot", "Spot"), ("fut", "Future"), ("spread_pct", "Spread %"),
           ("ann_pct", "Ann %"), ("days", "Days"), ("spread_lot", "Spread/lot"), ("score", "Score")]


def fetch(engine, tdt, expdt, syms=None):
    df = dk.q(engine, """
        SELECT sym, lot, cls AS fut, cash AS spot, oi, expdt, dt FROM tblfo
        WHERE dt = %(d)s AND expdt = %(e)s AND opt = 'XX'""", d=tdt, e=expdt).copy()
    for c in ("lot", "fut", "spot", "oi"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["lot", "fut", "spot"])
    df = df[(df["lot"] > 0) & (df["fut"] > 0) & (df["spot"] > 0)]
    return df[df["sym"].isin(syms)] if syms else df


def build(df, *, min_oi, min_spread, min_ann):
    d = df.copy()
    d["days"] = (pd.to_datetime(d["expdt"]) - pd.to_datetime(d["dt"])).dt.days
    d["spread"] = d["fut"] - d["spot"]
    d["spread_pct"] = d["spread"] / d["spot"] * 100
    d["ann_pct"] = np.where(d["days"] > 0, d["spread_pct"] * 365 / d["days"], np.nan)
    d["spread_lot"] = d["spread"] * d["lot"]
    d["cash_lot"] = d["spot"] * d["lot"]
    d = d[(d["oi"] >= min_oi) & (d["spread_pct"] >= min_spread) & (d["ann_pct"] >= min_ann)].copy()
    if d.empty:
        return d.assign(score=pd.Series(dtype=float))
    pct = lambda x: x.rank(pct=True)
    w = list(WEIGHTS.values())
    d["score"] = 100 * (w[0] * pct(d["spread_pct"]) + w[1] * pct(d["ann_pct"])
                        + w[2] * pct(d["oi"]) + w[3] * pct(d["spread_lot"]))
    return d.sort_values(["score", "ann_pct"], ascending=[False, False])


def parse_args():
    p = argparse.ArgumentParser(description="Cash-futures basis (buy cash, sell future) deals from tblfo")
    p.add_argument("--date", help="Trade date YYYY-MM-DD (default: latest in tblfo)")
    p.add_argument("--expdt", help="Futures expiry: YYYY-MM-DD or month (default: nearest >= --min-days away)")
    p.add_argument("--sym", help="Comma-separated symbols (default: all)")
    p.add_argument("--top", type=int, default=20, help="Rows in the top table (default 20)")
    p.add_argument("--min-oi", type=int, default=100, help="Min futures OI (default 100)")
    p.add_argument("--min-spread", type=float, default=0.25, help="Min spread %% of spot (default 0.25)")
    p.add_argument("--min-ann", type=float, default=0.0, help="Min annualised %% (default 0)")
    p.add_argument("--min-days", type=int, default=3, help="Skip expiries closer than this (default 3)")
    p.add_argument("--no-open", action="store_true", help="Don't open the HTML report in the browser")
    return p.parse_args()


def main():
    a = parse_args()
    engine = sdata.getEngine()
    tdt = dk.latest_date(engine, a.date)
    exps = dk.futures_expiries(engine, tdt)
    if a.expdt:
        expdt = dk.resolve_expiry(a.expdt, exps)
    else:
        far_enough = [e for e in exps if (pd.Timestamp(e) - pd.Timestamp(tdt)).days >= a.min_days]
        if not far_enough:
            raise SystemExit(f"No futures expiry at least {a.min_days} days after {tdt}")
        expdt = far_enough[0]

    raw = fetch(engine, tdt, expdt, dk.parse_syms(a.sym))
    if raw.empty:
        raise SystemExit(f"No futures rows in tblfo for {tdt} / expiry {expdt}")
    deals = build(raw, min_oi=a.min_oi, min_spread=a.min_spread, min_ann=a.min_ann)
    days = (pd.Timestamp(expdt) - pd.Timestamp(tdt)).days
    med = deals["ann_pct"].median() if len(deals) else np.nan

    print(f"Cash-futures deals | trade date {tdt} | expiry {expdt} ({days} days)")
    print(f"  {len(deals)} of {len(raw)} symbols pass the filters"
          + (f"; median annualised {med:.1f}%" if len(deals) else ""))
    print("\nTop deals")
    dk.console_table(deals, CONSOLE, min(a.top, 10))

    dk.OUT_DIR.mkdir(parents=True, exist_ok=True)
    tag = tdt.replace("-", "")
    deals.to_csv(dk.OUT_DIR / f"cash_fut_deals_{tag}.csv", index=False)
    path = dk.write_report(
        dk.OUT_DIR / f"cash_fut_deals_{tag}.html",
        title="Cash-futures basis deals",
        subtitle="Buy the stock in cash, sell the same-quantity future, hold to expiry.",
        kpis=[("Trade date", tdt), ("Expiry", expdt), ("Days to expiry", days),
              ("Deals", f"{len(deals)} of {len(raw)}"),
              ("Median annualised", "-" if not len(deals) else f"{med:.1f}%")],
        sections=[dk.section(f"Top {a.top} deals", dk.table(deals.head(a.top), COLS)),
                  dk.section(f"All {len(deals)} deals", dk.table(deals, COLS))],
        footer=(f"Filters: OI &ge; {a.min_oi:,} &middot; spread &ge; {a.min_spread}% of spot "
                f"&middot; annualised &ge; {a.min_ann}% &middot; expiry &ge; {a.min_days} days away.<br>"
                "Spread / lot is the gross profit per lot if the future converges to spot at expiry, "
                "before brokerage, STT, stamp duty and financing cost.<br>"
                "Score (0-100) = " + " + ".join(f"{int(v*100)}% {k}" for k, v in WEIGHTS.items()) + "."),
    )
    dk.finish(path, a.no_open)


if __name__ == "__main__":
    main()
