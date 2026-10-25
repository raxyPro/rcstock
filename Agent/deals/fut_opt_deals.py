# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------
"""
Hedged futures deals: the cheapest way to take a futures position with a
capped loss.

  BUY  = buy future  + buy PE   max loss / unit = (future - strike) + PE premium
  SELL = sell future + buy CE   max loss / unit = (strike - future) + CE premium

For every symbol it checks each strike near the future price (PE at or below
the future for BUY, CE at or above it for SELL), keeps the cheapest hedge and
ranks symbols. Writes an HTML report + CSV to output/deals/.

  --rank loss     (default) smallest max loss as % of the future
  --rank premium  smallest option premium paid as % of the future
  --allow-itm     also consider in-the-money hedges: smaller max loss, but the
                  price must move further before the trade makes money

    runag fut-opt-deals                          latest day, nearest expiry >= 3 days away
    runag fut-opt-deals --expdt NOV              another expiry (month or YYYY-MM-DD)
    runag fut-opt-deals --sym NIFTY,RELIANCE --top 20
    runag fut-opt-deals --range 2 --min-oi 500 --no-open
    runag fut-opt-deals --rank premium
"""
import argparse

import numpy as np
import pandas as pd
import srv_mysql as sdata

import dealkit as dk

COLS = [
    ("sym", "Symbol", None), ("fut", "Future", 2), ("stk", "Strike", 0), ("money_pct", "Strike vs fut %", 2),
    ("hedge", "Hedge premium", 2), ("hedge_pct", "Hedge cost %", 2), ("max_loss", "Max loss / unit", 2),
    ("loss_pct", "Max loss %", 2), ("loss_lot", "Max loss / lot", 0), ("breakeven", "Breakeven", 2),
    ("be_pct", "Move to profit %", 2), ("lot", "Lot", 0),
    ("opt_oi", "Option OI", 0), ("opt_vol", "Option vol", 0), ("vs_call", "Cheaper than option by", 2),
]
CONSOLE = [("sym", "Symbol"), ("fut", "Future"), ("stk", "Strike"), ("hedge", "Hedge"), ("hedge_pct", "Hedge %"),
           ("loss_pct", "Loss %"), ("loss_lot", "Loss/lot"), ("be_pct", "Move %")]


def fetch(engine, tdt, expdt, syms=None):
    df = dk.q(engine, """
        SELECT sym, stk, lot, opt, cls, oi, tvol FROM tblfo
        WHERE dt = %(d)s AND expdt = %(e)s AND opt IN ('CE','PE','XX') AND cls > 0""", d=tdt, e=expdt).copy()
    for c in ("stk", "lot", "cls", "oi", "tvol"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["tvol"] = df["tvol"].fillna(0)
    df = df.dropna(subset=["cls", "lot"])
    return df[df["sym"].isin(syms)] if syms else df


def build(df, *, rng, min_oi, min_vol, allow_itm, rank_by):
    """All hedged combinations per symbol/strike; returns (buys, sells) with every candidate row."""
    fut = df[df["opt"] == "XX"].groupby("sym").agg(fut=("cls", "first"), lot=("lot", "first"))
    opts = df[df["opt"].isin(["CE", "PE"])].merge(fut, left_on="sym", right_index=True, suffixes=("", "_f"))
    opts = opts[opts["lot"] == opts["lot_f"]].drop(columns="lot_f")
    opts["money_pct"] = (opts["stk"] - opts["fut"]) / opts["fut"] * 100
    opts = opts[(opts["money_pct"].abs() <= rng) & (opts["oi"] >= min_oi) & (opts["tvol"] >= min_vol)]

    # same-strike opposite option, to compare with simply buying that option instead
    other = opts.set_index(["sym", "stk", "opt"])["cls"]

    out = {}
    for side, hedge_opt, alt_opt in (("BUY", "PE", "CE"), ("SELL", "CE", "PE")):
        d = opts[opts["opt"] == hedge_opt].copy()
        if not allow_itm:   # protective side only: PE at/below the future, CE at/above it
            d = d[d["stk"] <= d["fut"]] if hedge_opt == "PE" else d[d["stk"] >= d["fut"]]
        d = d.rename(columns={"cls": "hedge", "oi": "opt_oi", "tvol": "opt_vol"})
        if side == "BUY":
            d["max_loss"] = d["fut"] - d["stk"] + d["hedge"]
            d["breakeven"] = d["fut"] + d["hedge"]
        else:
            d["max_loss"] = d["stk"] - d["fut"] + d["hedge"]
            d["breakeven"] = d["fut"] - d["hedge"]
        d = d[d["max_loss"] > 0]          # <= 0 would be a data glitch (riskless arbitrage)
        d["loss_pct"] = d["max_loss"] / d["fut"] * 100
        d["hedge_pct"] = d["hedge"] / d["fut"] * 100
        d["be_pct"] = (d["breakeven"] - d["fut"]).abs() / d["fut"] * 100
        d["loss_lot"] = d["max_loss"] * d["lot"]
        # BUY fut + PE behaves like a long call; SELL fut + CE like a long put (put-call parity)
        alt = pd.Series([other.get((s, k, alt_opt), np.nan) for s, k in zip(d["sym"], d["stk"])], index=d.index)
        d["vs_call"] = alt - d["max_loss"]
        d["side"] = side
        out[side] = d.sort_values([rank_by, "opt_oi"], ascending=[True, False])
    return out["BUY"], out["SELL"]


def best_per_symbol(d, rank_by):
    return d.groupby("sym", as_index=False).first().sort_values([rank_by, "opt_oi"], ascending=[True, False])


def parse_args():
    p = argparse.ArgumentParser(description="Futures hedged with CE/PE, ranked by cheapest hedge")
    p.add_argument("--date", help="Trade date YYYY-MM-DD (default: latest in tblfo)")
    p.add_argument("--expdt", help="Expiry: YYYY-MM-DD or month (default: nearest >= --min-days away)")
    p.add_argument("--sym", help="Comma-separated symbols (default: all)")
    p.add_argument("--top", type=int, default=10, help="Deals per side (default 10)")
    p.add_argument("--range", type=float, default=3.0, help="Strikes within +/- this %% of the future (default 3)")
    p.add_argument("--min-oi", type=int, default=100, help="Min OI on the hedge option (default 100)")
    p.add_argument("--min-vol", type=int, default=1, help="Min traded volume on the hedge option (default 1)")
    p.add_argument("--rank", choices=["loss", "premium"], default="loss",
                   help="Rank by smallest max loss (default) or smallest option premium")
    p.add_argument("--allow-itm", action="store_true", help="Also consider in-the-money hedge strikes")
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
            raise SystemExit(f"No futures expiry at least {a.min_days} days after {tdt}")
        expdt = ok[0]
    days = (pd.Timestamp(expdt) - pd.Timestamp(tdt)).days

    df = fetch(engine, tdt, expdt, dk.parse_syms(a.sym))
    if df.empty:
        raise SystemExit(f"No tblfo rows for {tdt} / expiry {expdt}")
    rank_by = "loss_pct" if a.rank == "loss" else "hedge_pct"
    buys, sells = build(df, rng=a.range, min_oi=a.min_oi, min_vol=a.min_vol,
                        allow_itm=a.allow_itm, rank_by=rank_by)
    best_buy, best_sell = best_per_symbol(buys, rank_by), best_per_symbol(sells, rank_by)
    rank_txt = "smallest max loss" if a.rank == "loss" else "smallest option premium"

    # console
    print(f"Hedged futures | trade date {tdt} | expiry {expdt} ({days} days) | {df['sym'].nunique()} symbols")
    print(f"  BUY fut + PE: {len(best_buy)} symbols   SELL fut + CE: {len(best_sell)} symbols"
          f"   ranked by {rank_txt}{'' if not a.allow_itm else ', ITM hedges allowed'}")
    for name, d in ((f"Top {a.top} BUY  (long future + buy PE)", best_buy),
                    (f"Top {a.top} SELL (short future + buy CE)", best_sell)):
        print(f"\n{name}")
        dk.console_table(d, CONSOLE, a.top)

    # files
    dk.OUT_DIR.mkdir(parents=True, exist_ok=True)
    tag = tdt.replace("-", "")
    pd.concat([best_buy, best_sell]).to_csv(dk.OUT_DIR / f"fut_opt_deals_{tag}.csv", index=False)
    buy_cols = COLS[:-1] + [("vs_call", "Cheaper than CE by", 2)]
    sell_cols = COLS[:-1] + [("vs_call", "Cheaper than PE by", 2)]
    path = dk.write_report(
        dk.OUT_DIR / f"fut_opt_deals_{tag}.html",
        title="Hedged futures deals",
        subtitle=f"Futures positions with a bought option as the hedge, ranked by {rank_txt}"
                 f"{' (in-the-money hedges allowed)' if a.allow_itm else ''}.",
        kpis=[("Trade date", tdt), ("Expiry", expdt), ("Days to expiry", days),
              ("BUY candidates", len(best_buy)), ("SELL candidates", len(best_sell)),
              ("Cheapest BUY", "-" if best_buy.empty else f"{best_buy.iloc[0]['sym']} {best_buy.iloc[0][rank_by]:.2f}%"),
              ("Cheapest SELL", "-" if best_sell.empty else f"{best_sell.iloc[0]['sym']} {best_sell.iloc[0][rank_by]:.2f}%")],
        sections=[
            dk.section(f"Top {a.top} BUY deals - buy future + buy PE",
                       dk.table(best_buy.head(a.top), buy_cols, neg=("money_pct", "vs_call"))),
            dk.section(f"Top {a.top} SELL deals - sell future + buy CE",
                       dk.table(best_sell.head(a.top), sell_cols, neg=("money_pct", "vs_call"))),
            dk.section(f"All BUY candidates ({len(best_buy)}, best strike per symbol)",
                       dk.table(best_buy, buy_cols, neg=("money_pct", "vs_call"))),
            dk.section(f"All SELL candidates ({len(best_sell)}, best strike per symbol)",
                       dk.table(best_sell, sell_cols, neg=("money_pct", "vs_call"))),
        ],
        footer=("BUY: max loss / unit = future - strike + PE premium (if price falls to or below the strike at expiry); "
                "upside is open above the breakeven = future + PE premium.<br>"
                "SELL: max loss / unit = strike - future + CE premium (if price rises to or above the strike); "
                "profit grows below the breakeven = future - CE premium.<br>"
                f"For each symbol the strike with the {rank_txt} is shown (within "
                f"&plusmn;{a.range}% of the future, option OI &ge; {a.min_oi:,}, volume &ge; {a.min_vol:,}"
                f"{', in-the-money strikes included' if a.allow_itm else ', PE at/below and CE at/above the future'}). "
                "Hedge cost % = option premium / future. Move to profit % = how far the price must move "
                "from the future price to reach breakeven.<br>"
                "Max loss / lot = max loss &times; lot size, before brokerage and taxes.<br>"
                "Cheaper than CE/PE by: a long future + PE pays off like a CE at the same strike (and short future + CE "
                "like a PE). A positive number means the hedged future costs less than just buying that option; "
                "negative means the option alone is cheaper. Futures also need margin, which buying an option does not."),
    )
    dk.finish(path, a.no_open)


if __name__ == "__main__":
    main()
