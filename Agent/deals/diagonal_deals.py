# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------
"""
ATM spread scanner (all F&O symbols): sell the short-expiry ATM option, buy the
long-expiry option at the same strike, for CE and PE. Every symbol is gated on
OI / volume / premium / debit %; passes are ranked by quality score.

Outputs (output/deals/): HTML report, CSV of every symbol x type (INCLUDED +
REJECTED with reason), and rows in rctemp.fo_deals_spread (replaced per run).

    runag diagonal-deals                                  latest day, next 2 expiries
    runag diagonal-deals --as-of 2026-10-16
    runag diagonal-deals --short-expiry OCT --long-expiry NOV
    runag diagonal-deals --sym NIFTY
    runag diagonal-deals --min-oi 1000 --min-vol 200 --min-prem 20 --max-debit 75   (index / large-cap)
    runag diagonal-deals --min-oi 200 --min-vol 25 --min-prem 5 --max-debit 90      (stocks, relaxed)
    runag diagonal-deals --no-db --no-open
"""
import argparse
from datetime import datetime

import numpy as np
import pandas as pd
import srv_mysql as sdata

import dealkit as dk

REPORT_NAME = "fo_deals_cal_eod_data"
DB_TABLE = "rctemp.fo_deals_spread"

CSV_COLS = [
    "rank", "status", "reject_reason", "type", "sym", "strike", "short_expdt", "long_expdt",
    "short_cls", "long_cls", "net_debit", "debit_pct", "efficiency", "rupee_liq_s", "rupee_liq_l",
    "short_oi", "long_oi", "min_oi", "short_vol", "long_vol", "short_ppd", "long_ppd", "ppd_ratio",
    "theta_ok", "quality_score", "as_of_dt",
]
COLS = [
    ("sym", "Symbol", None), ("strike", "Strike", 0), ("spot", "Spot", 2), ("short_cls", "Sell (short)", 2),
    ("long_cls", "Buy (long)", 2), ("net_debit", "Debit", 2), ("debit_pct", "Debit % of short", 1),
    ("efficiency", "Efficiency", None), ("min_oi", "Min OI", 0), ("short_vol", "Short vol", 0),
    ("long_vol", "Long vol", 0), ("ppd_ratio", "Decay ratio", 2), ("quality_score", "Quality", 2),
]
CONSOLE = [("sym", "Symbol"), ("strike", "Strike"), ("short_cls", "Sell"), ("long_cls", "Buy"),
           ("debit_pct", "Debit%"), ("efficiency", "Eff"), ("ppd_ratio", "Decay"), ("quality_score", "Quality")]


# ---------------------------------------------------------------- data
def actual_dt(engine, expiry, as_of):
    v = dk.q(engine, "SELECT MAX(dt) AS dt FROM tblfo WHERE expdt = %(e)s AND dt <= %(a)s",
             e=expiry, a=as_of).iloc[0]["dt"]
    return None if v is None or str(v) in ("None", "NaT") else str(v)[:10]


def chains(engine, expiry, dt, syms=None):
    """All CE/PE rows for one expiry on one date, every symbol in one query."""
    df = dk.q(engine, """
        SELECT sym, stk, opt, cls, oi, tvol, cash, DATEDIFF(expdt, dt) AS dte FROM tblfo
        WHERE expdt = %(e)s AND dt = %(d)s AND opt IN ('CE','PE') AND cls > 0 AND oi > 0""", e=expiry, d=dt).copy()
    for c in ("stk", "cls", "oi", "tvol", "cash", "dte"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["tvol"] = df["tvol"].fillna(0)
    df["ppd"] = np.where(df["dte"] > 0, df["cls"] / df["dte"], np.nan)
    return df[df["sym"].isin(syms)] if syms else df


# ---------------------------------------------------------------- scan
def efficiency(debit_pct, long_vol):
    if long_vol < 10:
        return "Poor"          # ghost strike
    if long_vol < 50:
        return "Fair"          # thin volume
    return "Excellent" if debit_pct < 30 else "Good" if debit_pct < 50 else "Fair" if debit_pct < 75 else "Poor"


def gate(s, l, a):
    if s.oi < a.min_oi or l.oi < a.min_oi:
        return f"low_oi (s:{int(s.oi)} l:{int(l.oi)} min:{a.min_oi})"
    if s.tvol < a.min_vol or l.tvol < a.min_vol:
        return f"low_vol (s:{int(s.tvol)} l:{int(l.tvol)} min:{a.min_vol})"
    if s.cls < a.min_prem:
        return f"low_prem (short_cls:{s.cls:.2f} min:{a.min_prem})"
    if l.cls <= s.cls:
        return f"no_calendar (long_cls:{l.cls:.2f} <= short_cls:{s.cls:.2f})"
    dp = (l.cls - s.cls) / s.cls * 100
    if dp > a.max_debit:
        return f"high_debit ({dp:.1f}% > max:{a.max_debit}%)"
    return ""


def scan(short, long, a, short_dt):
    rows = []
    long_by = {k: g for k, g in long.groupby("sym")}
    for sym, sg in short.groupby("sym"):
        lg = long_by.get(sym)
        if lg is None:
            continue
        spot = sg["cash"].dropna()
        spot = float(spot.iloc[0]) if len(spot) else float(sg["stk"].median())
        strikes = sg["stk"].unique()
        atm = float(strikes[np.abs(strikes - spot).argmin()])
        for opt in ("CE", "PE"):
            s = sg[(sg["stk"] == atm) & (sg["opt"] == opt)]
            l = lg[(lg["stk"] == atm) & (lg["opt"] == opt)]
            if s.empty or l.empty:
                continue
            s, l = s.iloc[0], l.iloc[0]
            reject = gate(s, l, a)
            debit = round(l.cls - s.cls, 2)
            debit_pct = round(debit / s.cls * 100, 1) if s.cls else 0.0
            ppd_ratio = round(s.ppd / l.ppd, 2) if l.ppd else 0.0
            quality = 0.0
            if not reject and debit > 0:
                liq = min(s.oi * s.cls, l.oi * l.cls) / 100_000
                quality = round(liq * (s.cls / debit) * (s.tvol / max(l.tvol, 1)), 4)
            rows.append({
                "rank": None, "status": "REJECTED" if reject else "INCLUDED", "reject_reason": reject,
                "type": opt, "sym": sym, "strike": atm, "spot": spot,
                "short_expdt": a.short_expiry, "long_expdt": a.long_expiry,
                "short_cls": s.cls, "long_cls": l.cls, "net_debit": debit, "debit_pct": debit_pct,
                "efficiency": efficiency(debit_pct, l.tvol),
                "rupee_liq_s": round(s.oi * s.cls / 100_000, 2), "rupee_liq_l": round(l.oi * l.cls / 100_000, 2),
                "short_oi": int(s.oi), "long_oi": int(l.oi), "min_oi": int(min(s.oi, l.oi)),
                "short_vol": int(s.tvol), "long_vol": int(l.tvol),
                "short_ppd": round(s.ppd, 4), "long_ppd": round(l.ppd, 4), "ppd_ratio": ppd_ratio,
                "theta_ok": ppd_ratio > 1.0, "quality_score": quality, "as_of_dt": short_dt,
            })
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    inc = df["status"] == "INCLUDED"
    df.loc[inc, "rank"] = df[inc].groupby("type")["quality_score"].rank(ascending=False, method="first")
    df["_so"] = (~inc).astype(int)
    return df.sort_values(["type", "_so", "rank", "sym"], na_position="last").drop(columns="_so")


# ---------------------------------------------------------------- DB
def save_to_db(engine, df, a):
    import sqlalchemy as sa
    cols = ["report_name", "run_date", "as_of_dt", "short_expdt", "long_expdt"] + [
        c for c in CSV_COLS if c not in ("short_expdt", "long_expdt", "as_of_dt")]
    out = df.assign(report_name=REPORT_NAME, run_date=datetime.now().date().isoformat(), as_of_dt=a.as_of)
    out["theta_ok"] = out["theta_ok"].astype(int)
    out = out[cols].astype(object).where(pd.notna(out[cols]), None)
    keys = {"report_name": REPORT_NAME, "as_of_dt": a.as_of, "short_expdt": a.short_expiry, "long_expdt": a.long_expiry}
    with engine.begin() as conn:
        deleted = conn.execute(sa.text(
            f"DELETE FROM {DB_TABLE} WHERE report_name=:report_name AND as_of_dt=:as_of_dt "
            f"AND short_expdt=:short_expdt AND long_expdt=:long_expdt"), keys).rowcount
        conn.execute(sa.text(
            f"INSERT INTO {DB_TABLE} ({', '.join('`'+c+'`' for c in cols)}) "
            f"VALUES ({', '.join(':'+c for c in cols)})"), out.to_dict("records"))
    return deleted, len(out)


# ---------------------------------------------------------------- main
def parse_args():
    p = argparse.ArgumentParser(description="ATM spread scanner across all F&O symbols")
    p.add_argument("--as-of", help="Data date YYYY-MM-DD (default: latest in tblfo; uses latest trading day <= this)")
    p.add_argument("--short-expiry", help="Short (sell) expiry: YYYY-MM-DD or month (default: next expiry)")
    p.add_argument("--long-expiry", help="Long (buy) expiry: YYYY-MM-DD or month (default: the one after)")
    p.add_argument("--sym", help="Comma-separated symbols (default: all)")
    p.add_argument("--min-oi", type=int, default=500, help="Min OI on each leg (default 500)")
    p.add_argument("--min-vol", type=int, default=50, help="Min traded volume on each leg (default 50)")
    p.add_argument("--min-prem", type=float, default=5.0, help="Min short premium in Rs (default 5)")
    p.add_argument("--max-debit", type=float, default=90.0, help="Max debit as %% of short premium (default 90)")
    p.add_argument("--top", type=int, default=10, help="Rows per side in the top tables (default 10)")
    p.add_argument("--no-db", action="store_true", help=f"Don't write to {DB_TABLE}")
    p.add_argument("--no-open", action="store_true", help="Don't open the HTML report in the browser")
    return p.parse_args()


def main():
    a = parse_args()
    engine = sdata.getEngine()
    a.as_of = dk.latest_date(engine, a.as_of)
    exps = dk.futures_expiries(engine, a.as_of)
    a.short_expiry = dk.resolve_expiry(a.short_expiry, exps) or (exps[0] if exps else None)
    a.long_expiry = dk.resolve_expiry(a.long_expiry, exps) or (exps[1] if len(exps) > 1 else None)
    if not (a.short_expiry and a.long_expiry) or a.short_expiry >= a.long_expiry:
        raise SystemExit(f"Need a short expiry before the long expiry; got {a.short_expiry} / {a.long_expiry}")

    short_dt, long_dt = actual_dt(engine, a.short_expiry, a.as_of), actual_dt(engine, a.long_expiry, a.as_of)
    if not (short_dt and long_dt):
        raise SystemExit(f"No tblfo data on or before {a.as_of} for {a.short_expiry} / {a.long_expiry}")
    syms = dk.parse_syms(a.sym)
    t0 = datetime.now()
    df = scan(chains(engine, a.short_expiry, short_dt, syms), chains(engine, a.long_expiry, long_dt, syms), a, short_dt)
    secs = (datetime.now() - t0).total_seconds()
    if df.empty:
        raise SystemExit("No symbol has the ATM strike in both expiries")

    inc = df[df["status"] == "INCLUDED"]
    calls = inc[inc["type"] == "CE"].sort_values("quality_score", ascending=False)
    puts = inc[inc["type"] == "PE"].sort_values("quality_score", ascending=False)
    rej = df[df["status"] == "REJECTED"]
    reasons = (rej["reject_reason"].str.split("(").str[0].str.strip().value_counts()
               .rename_axis("reason").reset_index(name="count"))
    nsym = df["sym"].nunique()

    # console
    print(f"ATM spreads | data {short_dt} | sell {a.short_expiry} / buy {a.long_expiry} | {nsym} symbols in {secs:.1f}s")
    print(f"  Included: CE {len(calls)}, PE {len(puts)}   Rejected: {len(rej)}"
          + (f" ({', '.join(f'{r} {c}' for r, c in reasons.itertuples(index=False))})" if len(rej) else ""))
    for name, d in (("Top CALL spreads", calls), ("Top PUT spreads", puts)):
        print(f"\n{name}")
        dk.console_table(d, CONSOLE, min(a.top, 5))

    # files + DB
    dk.OUT_DIR.mkdir(parents=True, exist_ok=True)
    tag = f"{short_dt.replace('-', '')}_{a.short_expiry.replace('-', '')[2:]}_{a.long_expiry.replace('-', '')[2:]}"
    df[CSV_COLS].to_csv(dk.OUT_DIR / f"diagonal_deals_{tag}.csv", index=False)
    if not a.no_db:
        try:
            deleted, inserted = save_to_db(engine, df, a)
            print(f"\nDB: replaced {deleted} rows with {inserted} in {DB_TABLE}")
        except Exception as e:
            print(f"\nDB write to {DB_TABLE} failed: {e}")

    t = lambda d: dk.table(d, COLS)
    path = dk.write_report(
        dk.OUT_DIR / f"diagonal_deals_{tag}.html",
        title="ATM spread scanner",
        subtitle=f"Sell the {a.short_expiry} ATM option, buy the {a.long_expiry} option at the same strike.",
        kpis=[("Data date", short_dt), ("Sell expiry", a.short_expiry), ("Buy expiry", a.long_expiry),
              ("Symbols scanned", nsym), ("Included CE / PE", f"{len(calls)} / {len(puts)}"), ("Rejected", len(rej))],
        sections=[dk.section(f"Top {a.top} call spreads", t(calls.head(a.top))),
                  dk.section(f"Top {a.top} put spreads", t(puts.head(a.top))),
                  dk.section("Why symbols were rejected",
                             dk.table(reasons, [("reason", "Reason", None), ("count", "Count", 0)], empty="None rejected.")),
                  dk.section(f"All included spreads ({len(inc)})",
                             dk.table(inc.sort_values("quality_score", ascending=False),
                                      [("sym", "Symbol", None), ("type", "Type", None)] + COLS[1:]))],
        footer=(f"Gates (each leg): OI &ge; {a.min_oi:,}, volume &ge; {a.min_vol:,}; short premium &ge; {a.min_prem}; "
                f"long premium above short; debit &le; {a.max_debit}% of short premium.<br>"
                "Debit % of short = net debit / short premium (lower is better). "
                "Efficiency: Excellent &lt;30%, Good &lt;50%, Fair &lt;75% or thin long-leg volume, else Poor.<br>"
                "Decay ratio = short premium-per-day / long premium-per-day; above 1 means the sold leg decays faster.<br>"
                "Quality = rupee liquidity (min OI &times; price, lakhs) &times; short premium / debit &times; short vol / long vol."),
    )
    dk.finish(path, a.no_open)


if __name__ == "__main__":
    main()
