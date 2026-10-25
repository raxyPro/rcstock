# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------
"""
Calendar spreads for ONE symbol, with its 5-day cash trend and futures term
structure. Looks at the N strikes nearest spot on each side. Writes an HTML
report + CSV to output/deals/.

    runag sym-deals HAL                      latest trading day, next 2 expiries
    runag sym-deals HAL --date 2026-10-16
    runag sym-deals NIFTY --cexp NOV --nexp DEC
    runag sym-deals RELIANCE --strikes 8 --no-open
    (old positional form still works: runag sym-deals HAL 2026-10-16 OCT NOV)
"""
import argparse

import numpy as np
import pandas as pd
import srv_mysql as sdata

import dealkit as dk

WEIGHTS = {"near ATM": 0.35, "low debit": 0.20, "deep OI": 0.20, "balanced OI": 0.10, "small moneyness": 0.15}

COLS = [
    ("stk", "Strike", 0), ("money_pct", "Money %", 2), ("near", "Sell (near)", 2), ("far", "Buy (far)", 2),
    ("debit", "Debit", 2), ("debit_pct", "Debit % spot", 2), ("lot", "Lot", 0),
    ("prem_in", "Premium in", 0), ("prem_out", "Premium out", 0), ("debit_lot", "Cost / lot", 0),
    ("near_oi", "Near OI", 0), ("far_oi", "Far OI", 0), ("score", "Score", 1),
]
CONSOLE = [("stk", "Strike"), ("near", "Sell"), ("far", "Buy"), ("debit", "Debit"),
           ("debit_lot", "Cost/lot"), ("min_oi", "Min OI"), ("score", "Score")]


# ---------------------------------------------------------------- data
def fetch_fo(engine, sym, tdt, cexp, nexp):
    df = dk.q(engine, """
        SELECT stk, lot, opt, cls, expdt, cash, oi FROM tblfo
        WHERE sym = %(s)s AND dt = %(d)s AND expdt IN (%(c)s, %(n)s) AND opt IN ('CE','PE','XX')""",
        s=sym, d=tdt, c=cexp, n=nexp).copy()
    df["expdt"] = pd.to_datetime(df["expdt"])
    for c in ("stk", "lot", "cls", "cash", "oi"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df.dropna(subset=["cls", "lot"])


def fetch_cash(engine, sym, tdt, days=5):
    df = dk.q(engine, """
        SELECT dt, cls, tvol FROM tblcm
        WHERE sym = %(s)s AND ss = 'EQ' AND dt <= %(d)s
        ORDER BY dt DESC LIMIT %(n)s""", s=sym, d=tdt, n=int(days))
    return df.sort_values("dt").reset_index(drop=True)


# ---------------------------------------------------------------- summaries
def cash_summary(cm, fo):
    """Spot + 5-day close/volume trend (falls back to tblfo spot for indices)."""
    out = {"spot": np.nan, "chg_pct": np.nan, "price_trend": "no cash data", "vol_trend": "-", "avg_vol": np.nan}
    if len(cm) >= 2:
        c0, c1 = float(cm["cls"].iloc[0]), float(cm["cls"].iloc[-1])
        v0, v1 = float(cm["tvol"].iloc[0]), float(cm["tvol"].iloc[-1])
        out.update(spot=c1, chg_pct=(c1 - c0) / c0 * 100 if c0 else np.nan, avg_vol=float(cm["tvol"].mean()))
        out["price_trend"] = "up" if c1 > c0 * 1.002 else "down" if c1 < c0 * 0.998 else "flat"
        out["vol_trend"] = ("rising" if v1 > v0 * 1.05 else "falling" if v1 < v0 * 0.95 else "mixed") if v0 > 0 else "-"
    if not np.isfinite(out["spot"]):
        spot = fo["cash"].dropna()
        out["spot"] = float(spot.iloc[0]) if len(spot) else np.nan
    return out


def futures_summary(fo, cexp, nexp, spot):
    fut = fo[fo["opt"] == "XX"].set_index("expdt")["cls"]
    nf = float(fut.get(pd.Timestamp(cexp), np.nan))
    ff = float(fut.get(pd.Timestamp(nexp), np.nan))
    spread = ff - nf
    curve = "contango" if spread > 0 else "backwardation" if spread < 0 else "flat" if np.isfinite(spread) else "-"
    return {"near_fut": nf, "far_fut": ff, "spread": spread, "near_basis": nf - spot,
            "far_basis": ff - spot, "curve": curve}


# ---------------------------------------------------------------- spreads
def nearest_strikes(fo, spot, opt, n):
    """n strikes closest to spot, preferring OTM side (CE >= spot, PE <= spot)."""
    stk = pd.Series(fo.loc[fo["opt"] == opt, "stk"].dropna().unique())
    if stk.empty or not np.isfinite(spot):
        return []
    stk = stk.iloc[(stk - spot).abs().argsort()]
    pref = stk[stk >= spot] if opt == "CE" else stk[stk <= spot]
    chosen = list(pref.head(n))
    chosen += [s for s in stk if s not in chosen][: n - len(chosen)]
    return chosen


def build_spreads(fo, cexp, nexp, opt, strikes, spot):
    if not strikes:
        return pd.DataFrame()
    o = fo[(fo["opt"] == opt) & fo["stk"].isin(strikes)]
    near = o[o["expdt"] == pd.Timestamp(cexp)][["stk", "cls", "oi", "lot"]] \
        .rename(columns={"cls": "near", "oi": "near_oi", "lot": "lot"})
    far = o[o["expdt"] == pd.Timestamp(nexp)][["stk", "cls", "oi", "lot"]] \
        .rename(columns={"cls": "far", "oi": "far_oi", "lot": "far_lot"})
    s = near.merge(far, on="stk")
    s = s[s["lot"] == s["far_lot"]].drop(columns="far_lot")
    if s.empty:
        return s
    s["spot"] = spot
    s["debit"] = s["far"] - s["near"]
    s["debit_lot"] = s["debit"] * s["lot"]
    s["prem_in"] = s["near"] * s["lot"]
    s["prem_out"] = s["far"] * s["lot"]
    s["debit_pct"] = s["debit"] / spot * 100
    s["money_pct"] = (s["stk"] - spot) / spot * 100
    s["min_oi"] = s[["near_oi", "far_oi"]].min(axis=1)
    s["oi_ratio"] = np.where(s["far_oi"] > 0, s["near_oi"] / s["far_oi"], np.nan)

    pct = lambda x, asc=True: x.rank(pct=True, ascending=asc)
    w = list(WEIGHTS.values())
    s["score"] = 100 * (
        w[0] * pct((s["stk"] - spot).abs(), False)
        + w[1] * pct(s["debit_pct"], False)
        + w[2] * pct(s["min_oi"])
        + w[3] * pct((s["oi_ratio"] - 1).abs().fillna(np.inf), False)
        + w[4] * pct(s["money_pct"].abs(), False))
    return s.sort_values(["score", "min_oi"], ascending=[False, False])


# ---------------------------------------------------------------- main
def parse_args():
    p = argparse.ArgumentParser(description="Calendar spreads for one symbol from tblfo/tblcm")
    p.add_argument("pos", nargs="*", help="SYMBOL [DATE [CEXP [NEXP]]]")
    p.add_argument("--sym", help="Symbol, e.g. HAL (default NIFTY)")
    p.add_argument("--date", "--tdt", dest="date", help="Trade date YYYY-MM-DD (default: latest in tblfo)")
    p.add_argument("--cexp", help="Near (sell) expiry: YYYY-MM-DD or month, e.g. OCT")
    p.add_argument("--nexp", help="Far (buy) expiry: YYYY-MM-DD or month")
    p.add_argument("--strikes", "--n-strikes", dest="strikes", type=int, default=5,
                   help="Strikes nearest spot per side (default 5)")
    p.add_argument("--days", "--lookback-days", dest="days", type=int, default=5,
                   help="Cash trend lookback in trading days (default 5)")
    p.add_argument("--no-open", action="store_true", help="Don't open the HTML report in the browser")
    a = p.parse_args()
    pos = a.pos + [None] * 4
    a.sym = (a.sym or pos[0] or "NIFTY").strip().upper()
    a.date = a.date or pos[1]
    a.cexp = a.cexp or pos[2]
    a.nexp = a.nexp or pos[3]
    return a


def main():
    a = parse_args()
    engine = sdata.getEngine()
    tdt = dk.latest_date(engine, a.date)
    exps = dk.futures_expiries(engine, tdt, sym=a.sym)
    if len(exps) < 2 and not (a.cexp and a.nexp):
        raise SystemExit(f"{a.sym}: need two futures expiries after {tdt}; found {exps or 'none'} - check the symbol")
    cexp = dk.resolve_expiry(a.cexp, exps) or exps[0]
    nexp = dk.resolve_expiry(a.nexp, exps) or exps[1]

    fo = fetch_fo(engine, a.sym, tdt, cexp, nexp)
    if fo.empty:
        raise SystemExit(f"No tblfo rows for {a.sym} on {tdt} for {cexp} / {nexp}")
    cs = cash_summary(fetch_cash(engine, a.sym, tdt, a.days), fo)
    spot = cs["spot"]
    fs = futures_summary(fo, cexp, nexp, spot)
    calls = build_spreads(fo, cexp, nexp, "CE", nearest_strikes(fo, spot, "CE", a.strikes), spot)
    puts = build_spreads(fo, cexp, nexp, "PE", nearest_strikes(fo, spot, "PE", a.strikes), spot)

    f2 = lambda v: "-" if v is None or not np.isfinite(v) else f"{v:,.2f}"
    # console
    print(f"{a.sym} calendar spreads | trade date {tdt} | sell {cexp} / buy {nexp}")
    print(f"  Spot {f2(spot)}  |  {a.days}-day: {cs['price_trend']} {f2(cs['chg_pct'])}%, volume {cs['vol_trend']}")
    print(f"  Futures {f2(fs['near_fut'])} / {f2(fs['far_fut'])}  spread {f2(fs['spread'])} ({fs['curve']})")
    for name, d in (("CALL calendars", calls), ("PUT calendars", puts)):
        print(f"\n{name}")
        dk.console_table(d, CONSOLE, a.strikes)

    # files
    dk.OUT_DIR.mkdir(parents=True, exist_ok=True)
    tag = f"{a.sym}_{tdt.replace('-', '')}"
    pd.concat([calls.assign(opt="CE"), puts.assign(opt="PE")]).to_csv(dk.OUT_DIR / f"sym_deals_{tag}.csv", index=False)
    t = lambda d: dk.table(d, COLS, neg=("money_pct",), empty="No matching strikes in both expiries.")
    path = dk.write_report(
        dk.OUT_DIR / f"sym_deals_{tag}.html",
        title=f"{a.sym} calendar spreads",
        subtitle=f"Sell {cexp}, buy {nexp}, same strike. {a.strikes} strikes nearest spot on each side.",
        kpis=[("Trade date", tdt), ("Spot", f2(spot)),
              (f"{a.days}-day close", f"{cs['price_trend']} {f2(cs['chg_pct'])}%"),
              (f"{a.days}-day volume", cs["vol_trend"]),
              ("Near / far future", f"{f2(fs['near_fut'])} / {f2(fs['far_fut'])}"),
              ("Futures spread", f"{f2(fs['spread'])} {fs['curve']}"),
              ("Near / far basis", f"{f2(fs['near_basis'])} / {f2(fs['far_basis'])}")],
        sections=[dk.section("Call calendars", t(calls)), dk.section("Put calendars", t(puts))],
        footer=("Premium in = near premium received per lot; premium out = far premium paid per lot.<br>"
                "Cost / lot = debit &times; lot size, the most you can lose on the spread.<br>"
                "Score (0-100) = " + " + ".join(f"{int(v*100)}% {k}" for k, v in WEIGHTS.items()) + "."),
        search=False,
    )
    dk.finish(path, a.no_open)


if __name__ == "__main__":
    main()
