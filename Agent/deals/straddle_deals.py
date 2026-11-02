# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------
"""
Long straddle deals: buy the ATM CE and the ATM PE (same strike, same expiry).
You profit if the price moves more than the total premium in either direction.

For every F&O symbol it takes the strike nearest spot that has both a CE and a PE,
and reports cost, breakevens, the move needed and an approximate implied volatility.
  - Top N cheapest stock straddles (cost as % of spot, lowest first)
  - Top N costliest stock straddles (highest first) - the richest premiums, i.e. where a
    straddle seller collects the most
  - Index straddles (NIFTY, BANKNIFTY ...) in their own table
  - The ATM straddle for every F&O stock
Writes an HTML report + CSV to output/deals/.

    runag straddle-deals                         nearest expiry >= 3 days away
    runag straddle-deals --expdt NOV             another expiry (month or YYYY-MM-DD)
    runag straddle-deals --rank iv               rank by implied volatility instead of cost %
    runag straddle-deals --rank lot              rank by cost per lot
    runag straddle-deals --top 20 --min-oi 500 --with-index
"""
import argparse

import numpy as np
import pandas as pd
import srv_mysql as sdata

import dealkit as dk

INDICES = {"NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY", "NIFTYNXT50", "SENSEX", "BANKEX", "SENSEX50"}

COLS = [
    ("sym", "Symbol", None), ("spot", "Spot", 2), ("stk", "ATM strike", 2), ("ce", "CE", 2), ("pe", "PE", 2),
    ("prem", "Straddle", 2), ("cost_pct", "Cost % spot", 2), ("lot", "Lot", 0), ("cost_lot", "Cost / lot", 0),
    ("be_dn", "Lower BE", 2), ("be_up", "Upper BE", 2), ("move_dn", "Move down %", 2), ("move_up", "Move up %", 2),
    ("iv", "Approx IV %", 1),
]
ALL_COLS = COLS + [("day_lot", "Decay / day / lot", 0), ("min_oi", "Min OI", 0), ("min_vol", "Min vol", 0),
                   ("liquid", "Liquid", None)]
CONSOLE = [("sym", "Symbol"), ("spot", "Spot"), ("stk", "Strike"), ("prem", "Straddle"), ("cost_pct", "Cost%"),
           ("cost_lot", "Cost/lot"), ("move_dn", "Down%"), ("move_up", "Up%"), ("iv", "IV%")]


def fetch(engine, tdt, expdt, syms=None):
    df = dk.q(engine, """
        SELECT sym, stk, lot, opt, cls, oi, tvol, cash FROM tblfo
        WHERE dt = %(d)s AND expdt = %(e)s AND opt IN ('CE','PE') AND cls > 0""", d=tdt, e=expdt).copy()
    for c in ("stk", "lot", "cls", "oi", "tvol", "cash"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["tvol"] = df["tvol"].fillna(0)
    df["oi"] = df["oi"].fillna(0)
    df = df.dropna(subset=["stk", "cls", "lot", "cash"])
    df = df[df["cash"] > 0]
    df["spot"] = df.groupby("sym")["cash"].transform("median")
    return df[df["sym"].isin(syms)] if syms else df


def build(df, days, min_oi, min_vol):
    """One ATM straddle per symbol: the strike nearest spot that has both a CE and a PE."""
    ce = df[df["opt"] == "CE"].set_index(["sym", "stk"])
    pe = df[df["opt"] == "PE"].set_index(["sym", "stk"])
    both = ce[["cls", "oi", "tvol", "lot", "spot"]].join(pe[["cls", "oi", "tvol", "lot"]], how="inner",
                                                          lsuffix="_ce", rsuffix="_pe").reset_index()
    both = both[both["lot_ce"] == both["lot_pe"]]
    if both.empty:
        return both
    both["dist"] = (both["stk"] - both["spot"]).abs()
    s = both.sort_values(["sym", "dist", "stk"]).groupby("sym", as_index=False).first()
    s = s.rename(columns={"cls_ce": "ce", "cls_pe": "pe", "lot_ce": "lot"})
    s["prem"] = s["ce"] + s["pe"]
    s["cost_pct"] = s["prem"] / s["spot"] * 100
    s["cost_lot"] = s["prem"] * s["lot"]
    s["be_up"] = s["stk"] + s["prem"]
    s["be_dn"] = s["stk"] - s["prem"]
    s["move_up"] = (s["be_up"] - s["spot"]) / s["spot"] * 100
    s["move_dn"] = (s["spot"] - s["be_dn"]) / s["spot"] * 100
    # Brenner-Subrahmanyam: ATM straddle ~ 0.8 x spot x IV x sqrt(T)  ->  IV ~ straddle / (0.8 spot sqrt(T))
    s["iv"] = s["prem"] / (0.8 * s["spot"] * np.sqrt(days / 365)) * 100
    s["day_lot"] = s["cost_lot"] / days
    s["min_oi"] = s[["oi_ce", "oi_pe"]].min(axis=1)
    s["min_vol"] = s[["tvol_ce", "tvol_pe"]].min(axis=1)
    s["liquid"] = np.where((s["min_oi"] >= min_oi) & (s["min_vol"] >= min_vol), "Yes", "No")
    s["is_index"] = s["sym"].str.upper().isin(INDICES)
    return s


def parse_args():
    p = argparse.ArgumentParser(description="Long straddle (buy ATM CE + PE) deals across all F&O symbols")
    p.add_argument("--date", help="Trade date YYYY-MM-DD (default: latest in tblfo)")
    p.add_argument("--expdt", help="Expiry: YYYY-MM-DD or month (default: nearest >= --min-days away)")
    p.add_argument("--sym", help="Comma-separated symbols (default: all)")
    p.add_argument("--top", type=int, default=10, help="Cheapest straddles to list (default 10)")
    p.add_argument("--rank", choices=["pct", "iv", "lot"], default="pct",
                   help="Cheapest by cost %% of spot (default), approx implied volatility, or cost per lot")
    p.add_argument("--with-index", action="store_true", help="Rank indices together with stocks in the top list")
    p.add_argument("--min-oi", type=int, default=100, help="Min OI on each leg for the top list (default 100)")
    p.add_argument("--min-vol", type=int, default=1, help="Min traded volume on each leg for the top list (default 1)")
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
    s = build(raw, days, a.min_oi, a.min_vol)
    if s.empty:
        raise SystemExit("No symbol has both a CE and a PE at the same strike")

    rank_col = {"pct": "cost_pct", "iv": "iv", "lot": "cost_lot"}[a.rank]
    rank_txt = {"pct": "cost as % of spot", "iv": "approx implied volatility", "lot": "cost per lot"}[a.rank]
    stocks = s[~s["is_index"]].sort_values("sym")
    indices = s[s["is_index"]].sort_values(rank_col)
    pool = s if a.with_index else stocks
    liquid = pool[pool["liquid"] == "Yes"]
    top = liquid.sort_values(rank_col).head(a.top)
    costly = liquid.sort_values(rank_col, ascending=False).head(a.top)
    med_cost = stocks["cost_pct"].median() if len(stocks) else np.nan
    med_iv = stocks["iv"].median() if len(stocks) else np.nan

    # console
    print(f"Long straddles | trade date {tdt} | expiry {expdt} ({days} days) | {len(stocks)} stocks, {len(indices)} indices")
    print(f"  Median stock straddle: {med_cost:.2f}% of spot, approx IV {med_iv:.1f}%   "
          f"(liquid = OI >= {a.min_oi:,} and volume >= {a.min_vol:,} on both legs)")
    print(f"\nTop {a.top} cheapest by {rank_txt}{' (stocks + indices)' if a.with_index else ' (stocks)'}")
    dk.console_table(top, CONSOLE, a.top)
    print(f"\nTop {a.top} costliest by {rank_txt}{' (stocks + indices)' if a.with_index else ' (stocks)'}")
    dk.console_table(costly, CONSOLE, a.top)
    if len(indices) and not a.with_index:
        print("\nIndices")
        dk.console_table(indices, CONSOLE, len(indices))

    # files
    dk.OUT_DIR.mkdir(parents=True, exist_ok=True)
    tag = tdt.replace("-", "")
    s.drop(columns=["dist"], errors="ignore").sort_values(["is_index", "sym"]).to_csv(
        dk.OUT_DIR / f"straddle_deals_{tag}.csv", index=False)
    sections = [dk.section(f"Top {a.top} cheapest long straddles - {rank_txt}"
                           f"{' (stocks and indices)' if a.with_index else ' (stocks)'}", dk.table(top, COLS)),
                dk.section(f"Top {a.top} costliest ATM straddles - {rank_txt}"
                           f"{' (stocks and indices)' if a.with_index else ' (stocks)'}", dk.table(costly, COLS))]
    if len(indices) and not a.with_index:
        sections.append(dk.section("Index straddles", dk.table(indices, COLS)))
    sections.append(dk.section(f"ATM straddle for every F&O stock ({len(stocks)})",
                               dk.table(stocks, ALL_COLS, empty="No stock straddles.")))
    path = dk.write_report(
        dk.OUT_DIR / f"straddle_deals_{tag}.html",
        title="Long straddle deals",
        subtitle=f"Buy the ATM CE and ATM PE, expiry {expdt}. Profit if the price moves beyond either breakeven.",
        kpis=[("Trade date", tdt), ("Expiry", expdt), ("Days to expiry", days),
              ("F&O stocks", len(stocks)), ("Indices", len(indices)),
              ("Median stock cost", f"{med_cost:.2f}% of spot"), ("Median approx IV", f"{med_iv:.1f}%"),
              ("Cheapest", "-" if top.empty else f"{top.iloc[0]['sym']} {top.iloc[0]['cost_pct']:.2f}%"),
              ("Costliest", "-" if costly.empty else f"{costly.iloc[0]['sym']} {costly.iloc[0]['cost_pct']:.2f}%")],
        sections=sections,
        footer=("ATM strike = the strike nearest spot that has both a CE and a PE. Straddle = CE + PE premium; "
                "cost / lot = straddle &times; lot = the most you can lose if the price is exactly at the strike at expiry.<br>"
                "Breakevens = strike &plusmn; straddle. Move up / down % = how far spot must move by expiry to break even.<br>"
                "Approx IV % = straddle / (0.8 &times; spot &times; &radic;(days/365)) - a quick estimate for comparing how "
                "expensive straddles are across stocks, not an exact implied volatility. Decay / day / lot = cost per lot "
                "/ days to expiry (average time decay if nothing moves).<br>"
                "Costliest list: the richest ATM premiums - expensive to buy, and the most premium for a straddle "
                "seller (who carries unlimited risk).<br>"
                f"Top lists: only straddles with OI &ge; {a.min_oi:,} and volume &ge; {a.min_vol:,} on both legs "
                "(the 'Liquid' column in the full table). End-of-day closing prices; brokerage and taxes not included."),
    )
    dk.finish(path, a.no_open)


if __name__ == "__main__":
    main()
