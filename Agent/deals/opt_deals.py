# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------
"""
Option sell / buy deals across all F&O symbols.

  SELL deals: strikes at least --sell-pct % away from spot (CE above, PE below),
              ranked by the HIGHEST premium earned per day to expiry.
              Per symbol the qualifying strike with the most premium is kept
              (the one closest to the n% line).
  BUY deals:  strikes within --buy-pct % of spot, ranked by the LOWEST premium
              (as % of spot). Per symbol the cheapest qualifying strike is kept.

Writes an HTML report + CSV to output/deals/.

    runag opt-deals                               sell >= 5% OTM, buy within 2% of spot
    runag opt-deals --sell-pct 8 --buy-pct 1      (short form: --sell 8 --buy 1)
    runag opt-deals --expdt NOV --top 20
    runag opt-deals --sell-rank lot               rank sells by Rs per day per lot instead of % of spot
    runag opt-deals --sym NIFTY,BANKNIFTY --min-oi 1000 --no-open
"""
import argparse

import numpy as np
import pandas as pd
import srv_mysql as sdata

import dealkit as dk

SELL_COLS = [
    ("sym", "Symbol", None), ("spot", "Spot", 2), ("stk", "Strike", 2), ("otm_pct", "OTM %", 2),
    ("prem", "Premium", 2), ("prem_day", "Premium / day", 2), ("day_pct", "% of spot / day", 3),
    ("ann_pct", "Annualised %", 1), ("lot", "Lot", 0), ("prem_lot", "Premium / lot", 0),
    ("lot_day", "Rs / day / lot", 0), ("oi", "OI", 0), ("tvol", "Volume", 0),
]
BUY_COLS = [
    ("sym", "Symbol", None), ("spot", "Spot", 2), ("stk", "Strike", 2), ("otm_pct", "OTM %", 2),
    ("prem", "Premium", 2), ("prem_pct", "Premium % spot", 2), ("lot", "Lot", 0), ("prem_lot", "Cost / lot", 0),
    ("breakeven", "Breakeven", 2), ("be_pct", "Move to breakeven %", 2), ("oi", "OI", 0), ("tvol", "Volume", 0),
]
SELL_CONSOLE = [("sym", "Symbol"), ("spot", "Spot"), ("stk", "Strike"), ("otm_pct", "OTM%"),
                ("prem", "Prem"), ("prem_day", "Prem/day"), ("lot_day", "Rs/day/lot"), ("ann_pct", "Ann%")]
BUY_CONSOLE = [("sym", "Symbol"), ("spot", "Spot"), ("stk", "Strike"), ("otm_pct", "OTM%"),
               ("prem", "Prem"), ("prem_pct", "Prem%"), ("prem_lot", "Cost/lot"), ("be_pct", "BE move%")]


def fetch(engine, tdt, expdt, syms=None):
    df = dk.q(engine, """
        SELECT sym, stk, lot, opt, cls, oi, tvol, cash FROM tblfo
        WHERE dt = %(d)s AND expdt = %(e)s AND opt IN ('CE','PE') AND cls > 0""", d=tdt, e=expdt).copy()
    for c in ("stk", "lot", "cls", "oi", "tvol", "cash"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["tvol"] = df["tvol"].fillna(0)
    df = df.dropna(subset=["stk", "cls", "lot", "cash"])
    df = df[df["cash"] > 0].rename(columns={"cls": "prem", "cash": "spot"})
    # one spot per symbol (the underlying close is repeated on every row)
    df["spot"] = df.groupby("sym")["spot"].transform("median")
    return df[df["sym"].isin(syms)] if syms else df


def add_metrics(d, days):
    d = d.copy()
    # distance out of the money: CE above spot, PE below spot (negative = in the money)
    d["otm_pct"] = np.where(d["opt"] == "CE", d["stk"] - d["spot"], d["spot"] - d["stk"]) / d["spot"] * 100
    d["prem_pct"] = d["prem"] / d["spot"] * 100
    d["prem_lot"] = d["prem"] * d["lot"]
    d["prem_day"] = d["prem"] / days
    d["day_pct"] = d["prem_pct"] / days
    d["ann_pct"] = d["day_pct"] * 365
    d["lot_day"] = d["prem_lot"] / days
    d["breakeven"] = np.where(d["opt"] == "CE", d["stk"] + d["prem"], d["stk"] - d["prem"])
    d["be_pct"] = (d["breakeven"] - d["spot"]).abs() / d["spot"] * 100
    return d


def sell_deals(d, opt, *, pct, rank_col, min_oi, min_vol, min_prem):
    s = d[(d["opt"] == opt) & (d["otm_pct"] >= pct) & (d["oi"] >= min_oi)
          & (d["tvol"] >= min_vol) & (d["prem"] >= min_prem)]
    if s.empty:
        return s
    best = s.sort_values("prem", ascending=False).groupby("sym", as_index=False).first()   # richest qualifying strike
    return best.sort_values(rank_col, ascending=False)


def buy_deals(d, opt, *, pct, rank_col, min_oi, min_vol, min_prem):
    b = d[(d["opt"] == opt) & (d["otm_pct"].abs() <= pct) & (d["oi"] >= min_oi)
          & (d["tvol"] >= min_vol) & (d["prem"] >= min_prem)]
    if b.empty:
        return b
    best = b.sort_values("prem").groupby("sym", as_index=False).first()                    # cheapest qualifying strike
    return best.sort_values(rank_col, ascending=True)


def parse_args():
    p = argparse.ArgumentParser(description="Top option SELL deals (premium per day) and BUY deals (cheapest near spot)")
    p.add_argument("--date", help="Trade date YYYY-MM-DD (default: latest in tblfo)")
    p.add_argument("--expdt", help="Expiry: YYYY-MM-DD or month (default: nearest >= --min-days away)")
    p.add_argument("--sym", help="Comma-separated symbols (default: all)")
    p.add_argument("--sell-pct", "--sell", dest="sell_pct", type=float, default=5.0, help="Sell strikes at least this %% OTM (default 5)")
    p.add_argument("--buy-pct", "--buy", dest="buy_pct", type=float, default=2.0, help="Buy strikes within this %% of spot (default 2)")
    p.add_argument("--sell-rank", choices=["pct", "lot"], default="pct",
                   help="Rank sells by premium/day as %% of spot (default) or Rs per day per lot")
    p.add_argument("--buy-rank", choices=["pct", "lot"], default="pct",
                   help="Rank buys by premium as %% of spot (default) or cost per lot")
    p.add_argument("--top", type=int, default=10, help="Deals per table (default 10)")
    p.add_argument("--min-oi", type=int, default=100, help="Min option OI (default 100)")
    p.add_argument("--min-vol", type=int, default=1, help="Min traded volume (default 1)")
    p.add_argument("--min-prem", type=float, default=0.5, help="Min premium in Rs (default 0.5)")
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
        ok = [e for e in exps if (pd.Timestamp(e) - pd.Timestamp(tdt)).days >= a.min_days]
        if not ok:
            raise SystemExit(f"No expiry at least {a.min_days} days after {tdt}")
        expdt = ok[0]
    days = (pd.Timestamp(expdt) - pd.Timestamp(tdt)).days
    if days <= 0:
        raise SystemExit(f"Expiry {expdt} is not after {tdt}")

    raw = fetch(engine, tdt, expdt, dk.parse_syms(a.sym))
    if raw.empty:
        raise SystemExit(f"No option rows in tblfo for {tdt} / expiry {expdt}")
    d = add_metrics(raw, days)

    f = dict(min_oi=a.min_oi, min_vol=a.min_vol, min_prem=a.min_prem)
    sr = "day_pct" if a.sell_rank == "pct" else "lot_day"
    br = "prem_pct" if a.buy_rank == "pct" else "prem_lot"
    sell_ce = sell_deals(d, "CE", pct=a.sell_pct, rank_col=sr, **f)
    sell_pe = sell_deals(d, "PE", pct=a.sell_pct, rank_col=sr, **f)
    buy_ce = buy_deals(d, "CE", pct=a.buy_pct, rank_col=br, **f)
    buy_pe = buy_deals(d, "PE", pct=a.buy_pct, rank_col=br, **f)
    sell_txt = "premium per day as % of spot" if a.sell_rank == "pct" else "Rs per day per lot"
    buy_txt = "premium as % of spot" if a.buy_rank == "pct" else "cost per lot"

    # console
    print(f"Option deals | trade date {tdt} | expiry {expdt} ({days} days) | {raw['sym'].nunique()} symbols")
    print(f"  SELL: >= {a.sell_pct}% OTM, highest {sell_txt}   BUY: within {a.buy_pct}% of spot, lowest {buy_txt}")
    n = min(a.top, 10)
    for name, df_, cols in ((f"Top SELL CE (strike >= {a.sell_pct}% above spot)", sell_ce, SELL_CONSOLE),
                            (f"Top SELL PE (strike >= {a.sell_pct}% below spot)", sell_pe, SELL_CONSOLE),
                            (f"Top BUY CE (strike within {a.buy_pct}% of spot)", buy_ce, BUY_CONSOLE),
                            (f"Top BUY PE (strike within {a.buy_pct}% of spot)", buy_pe, BUY_CONSOLE)):
        print(f"\n{name}")
        dk.console_table(df_, cols, n)

    # files
    dk.OUT_DIR.mkdir(parents=True, exist_ok=True)
    tag = tdt.replace("-", "")
    pd.concat([sell_ce.assign(deal="SELL"), sell_pe.assign(deal="SELL"),
               buy_ce.assign(deal="BUY"), buy_pe.assign(deal="BUY")]).to_csv(
        dk.OUT_DIR / f"opt_deals_{tag}.csv", index=False)
    top = a.top
    path = dk.write_report(
        dk.OUT_DIR / f"opt_deals_{tag}.html",
        title="Option sell & buy deals",
        subtitle=f"Expiry {expdt}. Sell: strikes &ge; {a.sell_pct}% out of the money, highest {sell_txt}. "
                 f"Buy: strikes within {a.buy_pct}% of spot, lowest {buy_txt}.",
        kpis=[("Trade date", tdt), ("Expiry", expdt), ("Days to expiry", days),
              ("Sell CE / PE", f"{len(sell_ce)} / {len(sell_pe)}"), ("Buy CE / PE", f"{len(buy_ce)} / {len(buy_pe)}")],
        sections=[
            dk.section(f"Top {top} SELL CE - strike at least {a.sell_pct}% above spot", dk.table(sell_ce.head(top), SELL_COLS)),
            dk.section(f"Top {top} SELL PE - strike at least {a.sell_pct}% below spot", dk.table(sell_pe.head(top), SELL_COLS)),
            dk.section(f"Top {top} BUY CE - strike within {a.buy_pct}% of spot", dk.table(buy_ce.head(top), BUY_COLS, neg=("otm_pct",))),
            dk.section(f"Top {top} BUY PE - strike within {a.buy_pct}% of spot", dk.table(buy_pe.head(top), BUY_COLS, neg=("otm_pct",))),
        ],
        footer=("OTM % = how far the strike is from spot on the out-of-the-money side (CE above, PE below); "
                "negative = in the money.<br>"
                f"Sell: per symbol the strike with the most premium among those &ge; {a.sell_pct}% OTM "
                "(normally the one closest to that line). Premium / day = premium / calendar days to expiry; "
                "Rs / day / lot = premium &times; lot / days. Selling options has unlimited (CE) or large (PE) risk "
                "and needs margin; these figures ignore margin, brokerage and taxes.<br>"
                f"Buy: per symbol the cheapest strike within &plusmn;{a.buy_pct}% of spot. Breakeven = strike &plusmn; premium; "
                "move to breakeven % = how far spot must move by expiry to break even.<br>"
                f"Filters: OI &ge; {a.min_oi:,}, volume &ge; {a.min_vol:,}, premium &ge; {a.min_prem}."),
    )
    dk.finish(path, a.no_open)


if __name__ == "__main__":
    main()
