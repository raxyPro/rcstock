# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------
"""
Calendar spread deals: sell the near option, buy the far option at the same strike.
Ranks CE (strike >= spot) and PE (strike <= spot) spreads; writes an HTML report + CSV to output/deals/.

The report has two parts:
  1. Index calendars (NIFTY by default), first in the report:
       weekly             sell this week's expiry, buy next week's
       weekly -> monthly  sell this week's expiry, buy the monthly (only when this week is not the monthly)
       monthly            sell this month's expiry, buy next month's
     each with call and put tables.
  2. All F&O symbols, monthly (near month / next month), as before.

    runag cal-deals                          latest trading day; NIFTY weekly + monthly, then all symbols
    runag cal-deals --date 2026-10-16        a past trading day
    runag cal-deals --sym NIFTY,RELIANCE     only these symbols in the all-symbols part
    runag cal-deals --cexp OCT --nexp NOV    expiries for the all-symbols part (month or YYYY-MM-DD)
    runag cal-deals --index NIFTY,BANKNIFTY  index section for these (BANKNIFTY has monthly only)
    runag cal-deals --index-only             just the index section
    runag cal-deals --index none             skip the index section
    runag cal-deals --top 20 --max-money 2 --index-money 1.5 --min-oi 500 --no-open
"""
import argparse

import numpy as np
import pandas as pd
import srv_mysql as sdata

import dealkit as dk

# score weights (sum = 1.0)
WEIGHTS = {"near ATM": 0.40, "low debit": 0.25, "deep OI": 0.15, "balanced OI": 0.05, "small moneyness": 0.15}

COLS = [
    ("sym", "Symbol", None), ("stk", "Strike", 0), ("spot", "Spot", 2), ("money_pct", "Money %", 2),
    ("near", "Sell (near)", 2), ("far", "Buy (far)", 2), ("debit", "Debit", 2),
    ("debit_pct", "Debit % spot", 2), ("lot", "Lot", 0), ("debit_lot", "Cost / lot", 0),
    ("near_oi", "Near OI", 0), ("far_oi", "Far OI", 0), ("score", "Score", 1),
]
# index tables: adds points from spot and far/near ratio (symbol stays first so the filter box works)
IDX_COLS = [
    ("sym", "Symbol", None), ("stk", "Strike", 0), ("pts", "Pts from spot", 0), ("money_pct", "Money %", 2),
    ("near", "Sell (near)", 2), ("far", "Buy (far)", 2), ("debit", "Debit", 2), ("far_near", "Far / near", 2),
    ("lot", "Lot", 0), ("debit_lot", "Cost / lot", 0), ("near_oi", "Near OI", 0), ("far_oi", "Far OI", 0),
    ("score", "Score", 1),
]
CONSOLE = [("sym", "Symbol"), ("stk", "Strike"), ("spot", "Spot"), ("near", "Sell"), ("far", "Buy"),
           ("debit", "Debit"), ("debit_lot", "Cost/lot"), ("score", "Score")]
IDX_CONSOLE = [("stk", "Strike"), ("pts", "Pts"), ("near", "Sell"), ("far", "Buy"), ("debit", "Debit"),
               ("debit_lot", "Cost/lot"), ("score", "Score")]


def fetch(engine, tdt, cexp, nexp, syms=None):
    df = dk.q(engine, """
        SELECT sym, stk, lot, opt, cls, expdt, cash, oi
        FROM tblfo
        WHERE dt = %(dt)s AND expdt IN (%(c)s, %(n)s) AND opt IN ('CE','PE','XX')""",
        dt=tdt, c=cexp, n=nexp).copy()
    df["expdt"] = pd.to_datetime(df["expdt"])
    for c in ("stk", "lot", "cls", "cash", "oi"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["sym", "lot", "cls", "cash"])
    return df[df["sym"].isin(syms)] if syms else df


def option_expiries(engine, tdt, sym):
    """All option expiries of one symbol trading on tdt (weeklies included), nearest first."""
    d = dk.q(engine, """
        SELECT DISTINCT expdt FROM tblfo
        WHERE dt = %(d)s AND sym = %(s)s AND opt IN ('CE','PE') AND expdt > %(d)s
        ORDER BY expdt""", d=tdt, s=sym)
    return [str(x)[:10] for x in d["expdt"]]


def build_spreads(df, cexp, nexp):
    """One row per (sym, strike, CE/PE) that trades in both expiries with the same lot."""
    c, n = pd.Timestamp(cexp), pd.Timestamp(nexp)
    opts = df[df["opt"].isin(["CE", "PE"])]
    keys = ["sym", "stk", "opt"]
    near = opts[opts["expdt"] == c][keys + ["cls", "oi", "lot", "cash"]] \
        .rename(columns={"cls": "near", "oi": "near_oi", "lot": "near_lot", "cash": "spot"})
    far = opts[opts["expdt"] == n][keys + ["cls", "oi", "lot"]] \
        .rename(columns={"cls": "far", "oi": "far_oi", "lot": "far_lot"})
    s = near.merge(far, on=keys)
    s = s[s["near_lot"] == s["far_lot"]].rename(columns={"near_lot": "lot"}).drop(columns="far_lot")

    s["debit"] = s["far"] - s["near"]
    s["debit_lot"] = s["debit"] * s["lot"]
    s["debit_pct"] = s["debit"] / s["spot"] * 100
    s["money_pct"] = (s["stk"] - s["spot"]) / s["spot"] * 100
    s["pts"] = s["stk"] - s["spot"]
    s["far_near"] = np.where(s["near"] > 0, s["far"] / s["near"], np.nan)
    s["min_oi"] = s[["near_oi", "far_oi"]].min(axis=1)
    s["oi_ratio"] = np.where(s["far_oi"] > 0, s["near_oi"] / s["far_oi"], np.nan)
    return s


def rank(s, *, min_oi, max_money, min_near):
    s = s[(s["min_oi"] >= min_oi) & (s["money_pct"].abs() <= max_money)
          & (s["near"] >= min_near) & (s["debit"] > 0)].copy()
    if s.empty:
        return s.assign(score=pd.Series(dtype=float))
    pct = lambda x, asc=True: x.rank(pct=True, ascending=asc)
    w = list(WEIGHTS.values())
    s["score"] = 100 * (
        w[0] * pct((s["stk"] - s["spot"]).abs(), False)
        + w[1] * pct(s["debit_pct"], False)
        + w[2] * pct(s["min_oi"])
        + w[3] * pct((s["oi_ratio"] - 1).abs().fillna(np.inf), False)
        + w[4] * pct(s["money_pct"].abs(), False))
    return s.sort_values(["score", "min_oi"], ascending=[False, False])


def split_rank(s, **kw):
    calls = rank(s[(s["opt"] == "CE") & (s["stk"] >= s["spot"])], **kw)
    puts = rank(s[(s["opt"] == "PE") & (s["stk"] <= s["spot"])], **kw)
    return calls, puts


def best_per_symbol(d):
    return d.groupby("sym", as_index=False).first().sort_values("score", ascending=False) if len(d) else d


# ---------------------------------------------------------------- index (NIFTY) calendars
def index_pairs(engine, tdt, sym):
    """[(label, near, far)] for one index: weekly, weekly -> monthly, monthly (duplicates dropped)."""
    opts = option_expiries(engine, tdt, sym)
    monthly = [e for e in dk.futures_expiries(engine, tdt, sym) if e in opts] or []
    pairs = []
    has_weekly = any(e not in monthly for e in opts)      # BANKNIFTY / FINNIFTY: monthly only
    if has_weekly and len(opts) >= 2:
        pairs.append(("Weekly", opts[0], opts[1]))
    if opts and monthly:
        m_after = next((m for m in monthly if m > opts[0]), None)
        if opts[0] not in monthly and m_after:
            pairs.append(("Weekly -> monthly", opts[0], m_after))
    if len(monthly) >= 2:
        pairs.append(("Monthly", monthly[0], monthly[1]))
    seen, out = set(), []
    for label, c, n in pairs:
        if (c, n) in seen:                     # e.g. an index with monthly expiries only
            continue
        seen.add((c, n))
        out.append((label, c, n))
    return out, opts, monthly


def days(tdt, e):
    return (pd.Timestamp(e) - pd.Timestamp(tdt)).days


def index_deals(engine, tdt, sym, kw, top):
    """Returns (rows for the CSV, report sections, console blocks, summary)."""
    pairs, opts, monthly = index_pairs(engine, tdt, sym)
    if not pairs:
        return [], [dk.section(f"{sym} calendars", f'<p class="empty">No {sym} option expiries on {tdt}.</p>')], [], {}
    csv_rows, sections, console, summary = [], [], [], {}
    for label, c, n in pairs:
        df = fetch(engine, tdt, c, n, [sym])
        s = build_spreads(df, c, n)
        calls, puts = split_rank(s, **kw)
        spot = float(s["spot"].iloc[0]) if len(s) else float("nan")
        tag = f"{label}: sell {pd.Timestamp(c):%d-%b} ({days(tdt, c)}d), buy {pd.Timestamp(n):%d-%b} ({days(tdt, n)}d)"
        for d in (calls, puts):
            csv_rows.append(d.assign(pair=label, near_exp=c, far_exp=n))
        summary[label] = (c, n, len(calls), len(puts))
        sections.append(dk.section(f"{sym} {tag}",
                                   f'<p class="sub">Spot {spot:,.2f}. Calls above spot, puts below spot.</p>'
                                   f"<h3>Calls</h3>{dk.table(calls.head(top), IDX_COLS, neg=('money_pct', 'pts'))}"
                                   f"<h3>Puts</h3>{dk.table(puts.head(top), IDX_COLS, neg=('money_pct', 'pts'))}"))
        console.append((f"{sym} {tag}", calls, puts))
    return csv_rows, sections, console, {"pairs": summary, "opts": opts, "monthly": monthly}


def parse_args():
    p = argparse.ArgumentParser(description="Rank calendar spread deals from tblfo")
    p.add_argument("--date", help="Trade date YYYY-MM-DD (default: latest in tblfo)")
    p.add_argument("--cexp", help="Near (sell) expiry, all-symbols part: YYYY-MM-DD or month, e.g. OCT (default: next expiry)")
    p.add_argument("--nexp", help="Far (buy) expiry, all-symbols part: YYYY-MM-DD or month (default: the one after)")
    p.add_argument("--sym", help="Comma-separated symbols for the all-symbols part, e.g. NIFTY,RELIANCE (default: all)")
    p.add_argument("--index", default="NIFTY",
                   help="Index section symbols, comma-separated (default NIFTY); 'none' to skip")
    p.add_argument("--index-only", action="store_true", help="Only the index section (skip all symbols)")
    p.add_argument("--index-money", type=float, default=2.0,
                   help="Index section: max |strike-spot|/spot %% (default 2 = about 500 Nifty points)")
    p.add_argument("--top", type=int, default=10, help="Rows per side in the top tables (default 10)")
    p.add_argument("--min-oi", type=int, default=100, help="Min OI on each leg (default 100)")
    p.add_argument("--max-money", type=float, default=3.0, help="Max |strike-spot|/spot %% (default 3)")
    p.add_argument("--min-near", type=float, default=0.05, help="Min near-leg premium (default 0.05)")
    p.add_argument("--no-open", action="store_true", help="Don't open the HTML report in the browser")
    return p.parse_args()


def main():
    a = parse_args()
    engine = sdata.getEngine()
    tdt = dk.latest_date(engine, a.date)
    tag = tdt.replace("-", "")
    dk.OUT_DIR.mkdir(parents=True, exist_ok=True)
    nsym = lambda d: d["sym"].nunique() if len(d) else 0
    t = lambda d: dk.table(d, COLS, neg=("money_pct",))
    sections, kpis = [], [("Trade date", tdt)]

    # ---- 1. index calendars (weekly + monthly)
    indices = [] if str(a.index).lower() in ("none", "no", "") else dk.parse_syms(a.index)
    idx_kw = dict(min_oi=a.min_oi, max_money=a.index_money, min_near=a.min_near)
    idx_rows = []
    for sym in indices:
        rows, secs, console, info = index_deals(engine, tdt, sym, idx_kw, a.top)
        idx_rows += rows
        sections += secs
        for label, (c, n, _nc, _npt) in (info.get("pairs") or {}).items():
            kpis.append((f"{sym} {label.lower()}", f"{pd.Timestamp(c):%d%b} / {pd.Timestamp(n):%d%b}"))
        print(f"\n{sym} calendars | trade date {tdt} | option expiries {', '.join(info.get('opts', [])[:6]) or 'none'}")
        for title, calls, puts in console:
            print(f"\n{title}")
            print("  calls"); dk.console_table(calls, IDX_CONSOLE, min(a.top, 5))
            print("  puts");  dk.console_table(puts, IDX_CONSOLE, min(a.top, 5))
    if idx_rows:
        pd.concat(idx_rows).to_csv(dk.OUT_DIR / f"cal_deals_index_{tag}.csv", index=False)

    # ---- 2. all symbols, monthly
    calls = puts = pd.DataFrame()
    if not a.index_only:
        exps = dk.futures_expiries(engine, tdt)
        if len(exps) < 2 and not (a.cexp and a.nexp):
            raise SystemExit(f"Need two futures expiries after {tdt}; found {exps}")
        cexp = dk.resolve_expiry(a.cexp, exps) or exps[0]
        nexp = dk.resolve_expiry(a.nexp, exps) or exps[1]

        df = fetch(engine, tdt, cexp, nexp, dk.parse_syms(a.sym))
        if df.empty:
            raise SystemExit(f"No tblfo rows for {tdt} with expiries {cexp} / {nexp}")
        s = build_spreads(df, cexp, nexp)
        calls, puts = split_rank(s, min_oi=a.min_oi, max_money=a.max_money, min_near=a.min_near)

        print(f"\nCalendar deals, all symbols | trade date {tdt} | sell {cexp} / buy {nexp}")
        print(f"  CE: {len(calls)} spreads, {nsym(calls)} symbols   PE: {len(puts)} spreads, {nsym(puts)} symbols")
        for name, d in (("Top CALL calendars", calls), ("Top PUT calendars", puts)):
            print(f"\n{name}")
            dk.console_table(d, CONSOLE, min(a.top, 5))
        pd.concat([calls, puts]).to_csv(dk.OUT_DIR / f"cal_deals_{tag}.csv", index=False)
        kpis += [("Sell expiry", cexp), ("Buy expiry", nexp),
                 ("Call spreads", f"{len(calls)} / {nsym(calls)} syms"), ("Put spreads", f"{len(puts)} / {nsym(puts)} syms")]
        sections += [dk.section(f"All symbols: top {a.top} call calendars ({cexp} / {nexp})", t(calls.head(a.top))),
                     dk.section(f"All symbols: top {a.top} put calendars ({cexp} / {nexp})", t(puts.head(a.top))),
                     dk.section("Best call calendar per symbol", t(best_per_symbol(calls))),
                     dk.section("Best put calendar per symbol", t(best_per_symbol(puts)))]

    path = dk.write_report(
        dk.OUT_DIR / f"cal_deals_{tag}.html",
        title="Calendar spread deals",
        subtitle=("Sell the near option, buy the far option at the same strike. "
                  + (f"{', '.join(indices)}: weekly and monthly calendars first; " if indices else "")
                  + ("then all F&O symbols, monthly." if not a.index_only else "")),
        kpis=kpis,
        sections=sections,
        footer=(f"Filters: min OI {a.min_oi:,} each leg &middot; strike within &plusmn;{a.max_money}% of spot "
                f"(index section &plusmn;{a.index_money}%) &middot; near premium &ge; {a.min_near} &middot; positive debit.<br>"
                f"Score (0-100) = " + " + ".join(f"{int(v*100)}% {k}" for k, v in WEIGHTS.items()) + ".<br>"
                "Cost / lot = debit &times; lot size, the most you can lose on the spread. "
                "Far / near = the far premium as a multiple of the near premium."),
    )
    dk.finish(path, a.no_open)


if __name__ == "__main__":
    main()
