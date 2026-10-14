"""
diagonal_scanner.py
────────────────────────────────────────────────────────────────
Diagonal Spread Scanner — RCPro Ventures LLP

Flow:
  1. Fetch distinct symbols from short expiry as of --as-of date
  2. For each symbol → fetch short + long expiry chain (as of same date)
  3. Apply gates (OI / vol / prem / debit%) — record reject reason
  4. Build CE + PE deal at ATM strike
  5. Rank by quality_score → export ONE CSV (all symbols, included + rejected)

────────────────────────────────────────────────────────────────
RUN COMMANDS
────────────────────────────────────────────────────────────────

  # Today's data — current expiry pair
  python diagonal_scanner.py --short-expiry 2026-05-26 --long-expiry 2026-06-30

  # Historical backrun — pick any past date + the expiries active on that date
  python diagonal_scanner.py --as-of 2026-04-15 --short-expiry 2026-04-24 --long-expiry 2026-05-29

  # Single symbol check on a past date
  python diagonal_scanner.py --as-of 2026-03-10 --short-expiry 2026-03-27 --long-expiry 2026-04-24 --sym NIFTY

  # Large-cap / index — tighter filters
  python diagonal_scanner.py --short-expiry 2026-05-26 --long-expiry 2026-06-30 --min-oi 1000 --min-vol 200 --min-prem 20 --max-debit 75

  # Stocks — relaxed filters
  python diagonal_scanner.py --short-expiry 2026-05-26 --long-expiry 2026-06-30 --min-oi 200 --min-vol 25 --min-prem 5 --max-debit 90

  # Show more rows on screen
  python diagonal_scanner.py --short-expiry 2026-05-26 --long-expiry 2026-06-30 --top 20

────────────────────────────────────────────────────────────────
CSV OUTPUT  (diagonals_SE<short>_LE<long>_AOD<as-of>_<ts>.csv)
────────────────────────────────────────────────────────────────
  Every scanned symbol appears in the CSV.
  Filter column  : status        → INCLUDED | REJECTED
  Filter column  : reject_reason → blank for included, reason for rejected
  Filter column  : type          → CE | PE
  Sort column    : rank          → 1-based rank within CE / PE group
                                   (blank for rejected rows)
  Info column    : as_of_dt      → actual DB date used (last trading day <= --as-of)
────────────────────────────────────────────────────────────────
"""

# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------

import sys
import argparse
import textwrap
from datetime import datetime, date

import pandas as pd
from tabulate import tabulate
import srv_mysql as aq


# ═══════════════════════════════════════════════════════════════
# DEFAULTS  (all overridden by CLI args)
# ═══════════════════════════════════════════════════════════════
DEFAULT_SHORT_EXPIRY = "2026-05-26"
DEFAULT_LONG_EXPIRY  = "2026-06-30"
DEFAULT_AS_OF        = date.today().strftime("%Y-%m-%d")   # today unless overridden
TOP_N                = 10
MIN_OI               = 500
MIN_VOL              = 50
MAX_DEBIT_PCT        = 90
MIN_PREM             = 5.0


# ═══════════════════════════════════════════════════════════════
# SQL  — every query is bounded by %(as_of)s so past data works
# ═══════════════════════════════════════════════════════════════

# Distinct symbols that had data on or before as_of for the given expiry
SQL_SYMS = """
    SELECT DISTINCT sym
    FROM   tblfo
    WHERE  expdt = %(expdt)s
      AND  dt    = (
          SELECT MAX(dt) FROM tblfo
          WHERE  expdt = %(expdt)s
            AND  dt   <= %(as_of)s
      )
    ORDER  BY sym
"""

# Full option chain for one symbol + expiry, as of the as_of date
SQL_CHAIN = """
    SELECT sym, stk, opt, cls, oi, tvol, dt,
           ROUND(cls / NULLIF(DATEDIFF(expdt, dt), 0), 4) AS ppd
    FROM   tblfo
    WHERE  sym   = %(sym)s
      AND  expdt = %(expdt)s
      AND  dt    = (
          SELECT MAX(dt) FROM tblfo
          WHERE  sym   = %(sym)s
            AND  expdt = %(expdt)s
            AND  dt   <= %(as_of)s
      )
      AND  opt  IN ('CE','PE')
      AND  cls  > 0
      AND  oi   > 0
    ORDER  BY stk
"""

# Spot price as of the as_of date (most recent cash price on or before that date)
SQL_SPOT = """
    SELECT cash FROM tblfo
    WHERE  sym  = %(sym)s
      AND  cash IS NOT NULL
      AND  cash > 0
      AND  dt  <= %(as_of)s
    ORDER  BY dt DESC
    LIMIT  1
"""

# Verify what actual DB date will be used for a given expiry + as_of
SQL_ACTUAL_DT = """
    SELECT MAX(dt) AS actual_dt
    FROM   tblfo
    WHERE  expdt = %(expdt)s
      AND  dt   <= %(as_of)s
"""


# ═══════════════════════════════════════════════════════════════
# DB HELPERS
# ═══════════════════════════════════════════════════════════════

def get_engine():
    return aq.getEngine()


def qry(engine, sql: str, params: dict) -> pd.DataFrame:
    """Execute a parameterised query via SQLAlchemy engine."""
    return pd.read_sql_query(sql, engine, params=params)


def validate_date(s: str, label: str) -> str:
    """Parse and validate a YYYY-MM-DD date string. Exit on error."""
    try:
        datetime.strptime(s, "%Y-%m-%d")
        return s
    except ValueError:
        print(f"\n[ERROR] {label} must be YYYY-MM-DD, got: {s!r}")
        sys.exit(1)


def resolve_actual_dt(engine, expiry: str, as_of: str) -> str | None:
    """Return the latest DB dt <= as_of for this expiry, or None if no data."""
    df = qry(engine, SQL_ACTUAL_DT, {"expdt": expiry, "as_of": as_of})
    val = df.iloc[0]["actual_dt"] if not df.empty else None
    return str(val) if val and str(val) != "None" else None


# ═══════════════════════════════════════════════════════════════
# CORE LOGIC
# ═══════════════════════════════════════════════════════════════

def get_symbols(engine, short_expiry: str, as_of: str,
                sym_filter: str | None) -> list[str]:
    """Fetch symbols available in tblfo for the short expiry on or before as_of."""
    df   = qry(engine, SQL_SYMS, {"expdt": short_expiry, "as_of": as_of})
    syms = df["sym"].tolist()
    if sym_filter:
        syms = [s for s in syms if s == sym_filter.upper()]
    return syms


def get_chain(engine, sym: str, expiry: str, as_of: str) -> pd.DataFrame:
    """Fetch option chain for sym+expiry as of as_of date."""
    return qry(engine, SQL_CHAIN,
               {"sym": sym, "expdt": expiry, "as_of": as_of})


def get_spot(engine, sym: str, as_of: str) -> float | None:
    """Fetch most recent spot price on or before as_of."""
    df = qry(engine, SQL_SPOT, {"sym": sym, "as_of": as_of})
    return float(df.iloc[0]["cash"]) if not df.empty else None


def find_atm_strike(chain: pd.DataFrame, spot: float) -> float | None:
    """Return strike closest to spot."""
    strikes = chain["stk"].unique()
    return float(min(strikes, key=lambda x: abs(x - spot))) if len(strikes) else None


def quality_score(short_row: pd.Series, long_row: pd.Series) -> float:
    """
    Composite = rupee_liquidity × premium_efficiency × volume_balance

      rupee_liquidity   : LEAST(oi×cls) / 100K  — penny-proof depth
      premium_efficiency: short_cls / net_debit
      volume_balance    : short_tvol / long_tvol
    """
    net_debit = float(long_row["cls"]) - float(short_row["cls"])
    if net_debit <= 0:
        return 0.0
    liq   = min(float(short_row["oi"]) * float(short_row["cls"]),
                float(long_row["oi"])  * float(long_row["cls"])) / 100_000.0
    eff   = float(short_row["cls"]) / net_debit
    vol_b = float(short_row["tvol"]) / max(float(long_row["tvol"]), 1)
    return round(liq * eff * vol_b, 4)


def efficiency_label(debit_pct: float, long_vol: int) -> str:
    """Human-readable efficiency bucket."""
    if long_vol < 10:    return "Poor"        # ghost strike
    if long_vol < 50:    return "Fair"         # thin volume
    if debit_pct < 30:   return "Excellent"
    if debit_pct < 50:   return "Good"
    if debit_pct < 75:   return "Fair"
    return "Poor"


def build_row(sym: str, opt_type: str,
              short_row: pd.Series, long_row: pd.Series,
              short_expiry: str, long_expiry: str,
              status: str, reject_reason: str = "") -> dict:
    """Build one CSV row — works for both INCLUDED and REJECTED deals."""
    short_cls = float(short_row["cls"])
    long_cls  = float(long_row["cls"])
    net_debit = round(long_cls - short_cls, 2)
    debit_pct = round(net_debit / short_cls * 100, 1) if short_cls else 0.0
    short_ppd = float(short_row["ppd"])
    long_ppd  = float(long_row["ppd"])
    ppd_ratio = round(short_ppd / long_ppd, 2) if long_ppd else 0.0
    short_vol = int(short_row["tvol"])
    long_vol  = int(long_row["tvol"])

    return {
        "rank":          None,           # filled later for INCLUDED rows
        "status":        status,
        "reject_reason": reject_reason,
        "type":          opt_type,
        "sym":           sym,
        "strike":        float(short_row["stk"]),
        "short_expdt":   short_expiry,
        "long_expdt":    long_expiry,
        "short_cls":     short_cls,
        "long_cls":      long_cls,
        "net_debit":     net_debit,
        "debit_pct":     debit_pct,
        "efficiency":    efficiency_label(debit_pct, long_vol),
        "short_oi":      int(short_row["oi"]),
        "long_oi":       int(long_row["oi"]),
        "min_oi":        int(min(float(short_row["oi"]), float(long_row["oi"]))),
        "rupee_liq_s":   round(float(short_row["oi"]) * short_cls / 100_000, 2),
        "rupee_liq_l":   round(float(long_row["oi"])  * long_cls  / 100_000, 2),
        "short_vol":     short_vol,
        "long_vol":      long_vol,
        "short_ppd":     short_ppd,
        "long_ppd":      long_ppd,
        "ppd_ratio":     ppd_ratio,
        "theta_ok":      ppd_ratio > 1.0,
        "quality_score": quality_score(short_row, long_row) if status == "INCLUDED" else 0.0,
        "as_of_dt":      str(short_row["dt"]),   # actual DB date used
    }


def scan(engine,
         syms: list[str],
         short_expiry: str,
         long_expiry: str,
         as_of: str,
         min_oi: int,
         min_vol: int,
         min_prem: float,
         max_debit: float) -> tuple[list, list, list]:
    """
    Symbol-by-symbol scan. Returns (ce_included, pe_included, all_rows).
    all_rows includes every attempted sym×type with status + reject_reason.
    """
    ce_included, pe_included, all_rows = [], [], []
    total = len(syms)

    for idx, sym in enumerate(syms, 1):
        print(f"  [{idx:>3}/{total}]  {sym:<20}", end="\r", flush=True)

        short_chain = get_chain(engine, sym, short_expiry, as_of)
        long_chain  = get_chain(engine, sym, long_expiry,  as_of)

        if short_chain.empty or long_chain.empty:
            continue

        spot = get_spot(engine, sym, as_of)
        if not spot:
            spot = float(short_chain["stk"].median())

        atm = find_atm_strike(short_chain, spot)
        if not atm:
            continue

        for opt_type, included_list in (("CE", ce_included), ("PE", pe_included)):
            s_rows = short_chain[(short_chain["stk"] == atm) &
                                 (short_chain["opt"] == opt_type)]
            l_rows = long_chain[(long_chain["stk"]  == atm) &
                                (long_chain["opt"]  == opt_type)]

            if s_rows.empty or l_rows.empty:
                continue

            s = s_rows.iloc[0]
            l = l_rows.iloc[0]

            # ── gates in order — first failure wins ──────────
            reject = ""
            if float(s["oi"]) < min_oi or float(l["oi"]) < min_oi:
                reject = f"low_oi (s:{int(s['oi'])} l:{int(l['oi'])} min:{min_oi})"
            elif float(s["tvol"]) < min_vol or float(l["tvol"]) < min_vol:
                reject = f"low_vol (s:{int(s['tvol'])} l:{int(l['tvol'])} min:{min_vol})"
            elif float(s["cls"]) < min_prem:
                reject = f"low_prem (short_cls:{float(s['cls']):.2f} min:{min_prem})"
            elif float(l["cls"]) <= float(s["cls"]):
                reject = (f"no_calendar (long_cls:{float(l['cls']):.2f}"
                          f" <= short_cls:{float(s['cls']):.2f})")
            else:
                net_d = float(l["cls"]) - float(s["cls"])
                dp    = net_d / float(s["cls"]) * 100
                if dp > max_debit:
                    reject = f"high_debit ({dp:.1f}% > max:{max_debit}%)"

            row = build_row(sym, opt_type, s, l,
                            short_expiry, long_expiry,
                            "REJECTED" if reject else "INCLUDED",
                            reject)
            if not reject:
                included_list.append(row)
            all_rows.append(row)

    print(" " * 55, end="\r")
    return ce_included, pe_included, all_rows


# ═══════════════════════════════════════════════════════════════
# OUTPUT
# ═══════════════════════════════════════════════════════════════

DISPLAY_COLS = [
    "sym", "type", "strike",
    "short_cls", "long_cls", "net_debit", "debit_pct", "efficiency",
    "short_oi", "long_oi", "short_ppd", "long_ppd", "ppd_ratio", "theta_ok",
    "quality_score", "as_of_dt",
]

CSV_COL_ORDER = [
    "rank", "status", "reject_reason", "type", "sym", "strike",
    "short_expdt", "long_expdt",
    "short_cls", "long_cls", "net_debit", "debit_pct", "efficiency",
    "rupee_liq_s", "rupee_liq_l",
    "short_oi", "long_oi", "min_oi",
    "short_vol", "long_vol",
    "short_ppd", "long_ppd", "ppd_ratio", "theta_ok",
    "quality_score", "as_of_dt",
]


REPORT_NAME = "fo_deals_cal_eod_data"
DB_TARGET   = "rctemp"
TABLE       = "fo_deals_spread"

SQL_DELETE_RUN = f"""
    DELETE FROM `{DB_TARGET}`.`{TABLE}`
    WHERE  report_name  = :report_name
      AND  as_of_dt     = :as_of_dt
      AND  short_expdt  = :short_expdt
      AND  long_expdt   = :long_expdt
"""


# ── DB WRITE HELPERS ────────────────────────────────────────────────────────

def save_to_db(engine, all_rows: list,
               short_expiry: str, long_expiry: str, as_of: str) -> int:
    """
    Delete existing rows for this report+as_of+expiry pair, then bulk-insert
    all rows (INCLUDED and REJECTED both go in — status column distinguishes them).
    Returns count of rows inserted.
    """
    if not all_rows:
        return 0

    import sqlalchemy as sa
    run_date = datetime.now().date().isoformat()

    # build insert payload — only columns that exist in the table
    db_cols = [
        "report_name", "run_date", "as_of_dt", "short_expdt", "long_expdt",
        "rank", "status", "reject_reason", "type", "sym", "strike",
        "short_cls", "long_cls", "net_debit", "debit_pct", "efficiency",
        "rupee_liq_s", "rupee_liq_l",
        "short_oi", "long_oi", "min_oi",
        "short_vol", "long_vol",
        "short_ppd", "long_ppd", "ppd_ratio", "theta_ok",
        "quality_score",
    ]

    rows_to_insert = []
    for r in all_rows:
        row = {
            "report_name": REPORT_NAME,
            "run_date":    run_date,
            "as_of_dt":    as_of,
            "short_expdt": short_expiry,
            "long_expdt":  long_expiry,
        }
        for col in db_cols[5:]:          # skip the 5 we just set above
            val = r.get(col)
            # convert bool → int for MySQL TINYINT
            if isinstance(val, bool):
                val = int(val)
            row[col] = val
        rows_to_insert.append(row)

    params = {
        "report_name": REPORT_NAME,
        "as_of_dt":    as_of,
        "short_expdt": short_expiry,
        "long_expdt":  long_expiry,
    }

    with engine.begin() as conn:
        # delete matching rows first
        del_result = conn.execute(sa.text(SQL_DELETE_RUN), params)
        deleted = del_result.rowcount

        # bulk insert
        tbl_ref = sa.text(
            f"INSERT INTO `{DB_TARGET}`.`{TABLE}` "
            f"({', '.join('`' + c + '`' for c in db_cols)}) "
            f"VALUES ({', '.join(':' + c for c in db_cols)})"
        )
        conn.execute(tbl_ref, rows_to_insert)

    print(f"  [DB] Deleted {deleted} old rows, inserted {len(rows_to_insert)} rows "
          f"→ {DB_TARGET}.{TABLE}")
    return len(rows_to_insert)


def print_header(title: str):
    line = "─" * 76
    print(f"\n{line}\n  {title}\n{line}")


def print_deals(deals: list, label: str, top_n: int,
                short_expiry: str, long_expiry: str):
    """Print top N deals to console."""
    print_header(f"TOP {top_n} {label} DIAGONALS  |  "
                 f"Short: {short_expiry}  →  Long: {long_expiry}")
    if not deals:
        print("  No qualifying deals found.")
        return

    df  = (pd.DataFrame(deals)
             .sort_values("quality_score", ascending=False)
             .head(top_n)
             .reset_index(drop=True))
    out = df[[c for c in DISPLAY_COLS if c in df.columns]].copy()
    out.columns = [c.replace("_", " ").title() for c in out.columns]

    print(tabulate(out, headers="keys", tablefmt="rounded_outline",
                   showindex=True, floatfmt=".2f", numalign="right"))

    src = pd.DataFrame(deals)
    print(f"\n  Deals found    : {len(deals)}  (showing top {min(top_n, len(deals))})")
    print(f"  Avg net debit  : {src['net_debit'].mean():.2f}")
    print(f"  Theta-positive : {src['theta_ok'].mean()*100:.0f}% of qualifying deals")


def export_csv(ce_included: list, pe_included: list, all_rows: list,
               short_expiry: str, long_expiry: str, as_of: str) -> str:
    """
    One CSV — every sym×type row, INCLUDED + REJECTED.
      INCLUDED rows : rank filled (1-based within CE / PE group by quality_score)
      REJECTED rows : rank blank, reject_reason populated
    Sorted: type ASC → status (INCLUDED first) → rank ASC
    """
    if not all_rows:
        print("\n  [EXPORT] Nothing to export.")
        return ""

    # assign rank within each type group
    for deals in (ce_included, pe_included):
        ranked = sorted(deals, key=lambda x: x["quality_score"], reverse=True)
        for i, row in enumerate(ranked, 1):
            row["rank"] = i

    df = pd.DataFrame(all_rows)
    col_order = [c for c in CSV_COL_ORDER if c in df.columns]
    df = df[col_order]

    df["_so"] = df["status"].map({"INCLUDED": 0, "REJECTED": 1})
    df = (df.sort_values(["type", "_so", "rank"],
                         ascending=[True, True, True],
                         na_position="last")
            .drop(columns=["_so"]))

    # filename encodes all three key dates
    se = short_expiry.replace("-", "")   # 20260526
    le = long_expiry.replace("-", "")    # 20260630
    ao = as_of.replace("-", "")          # 20260415
    ts = datetime.now().strftime("%H%M%S")
    fn = str(agent_env.OUTPUT_DIR / f"diagonals_SE{se}_LE{le}_AOD{ao}_{ts}.csv")
    df.to_csv(fn, index=False)

    n_inc = (df["status"] == "INCLUDED").sum()
    n_rej = (df["status"] == "REJECTED").sum()
    print(f"\n  [EXPORT] {fn}")
    print(f"           {len(df)} rows total  —  "
          f"INCLUDED: {n_inc}  |  REJECTED: {n_rej}")
    print(f"           CE: {(df[(df.status=='INCLUDED')&(df.type=='CE')]).shape[0]} included"
          f"   PE: {(df[(df.status=='INCLUDED')&(df.type=='PE')]).shape[0]} included")

    rej_df = df[df["status"] == "REJECTED"]
    if not rej_df.empty:
        reasons = (rej_df["reject_reason"]
                   .str.split("(").str[0].str.strip()
                   .value_counts())
        print("\n  Rejection breakdown:")
        for reason, cnt in reasons.items():
            print(f"    {reason:<28} {cnt:>4} deals")
    return fn


# ═══════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════

def parse_args():
    p = argparse.ArgumentParser(
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description=textwrap.dedent("""\
            Diagonal Spread Scanner — RCPro Ventures LLP
            Use --as-of for historical backruns on any past trading date.
        """),
    )
    p.add_argument("--as-of",        type=str,   default=DEFAULT_AS_OF,
                   help=f"Data date YYYY-MM-DD (default: today {DEFAULT_AS_OF}). "
                        "Uses latest DB date <= this date.")
    p.add_argument("--short-expiry", type=str,   default=DEFAULT_SHORT_EXPIRY,
                   help=f"Short leg expiry YYYY-MM-DD (default {DEFAULT_SHORT_EXPIRY})")
    p.add_argument("--long-expiry",  type=str,   default=DEFAULT_LONG_EXPIRY,
                   help=f"Long leg expiry YYYY-MM-DD (default {DEFAULT_LONG_EXPIRY})")
    p.add_argument("--sym",          type=str,   default=None,
                   help="Single symbol only e.g. NIFTY")
    p.add_argument("--min-oi",       type=int,   default=MIN_OI,
                   help=f"Min OI on EACH leg (default {MIN_OI})")
    p.add_argument("--min-vol",      type=int,   default=MIN_VOL,
                   help=f"Min today's volume on EACH leg (default {MIN_VOL})")
    p.add_argument("--min-prem",     type=float, default=MIN_PREM,
                   help=f"Min short_cls in Rs (default {MIN_PREM})")
    p.add_argument("--max-debit",    type=float, default=MAX_DEBIT_PCT,
                   help=f"Max net_debit as %% of short_cls (default {MAX_DEBIT_PCT})")
    p.add_argument("--top",          type=int,   default=TOP_N,
                   help=f"Rows to print on screen (default {TOP_N}; CSV has all)")
    return p.parse_args()


def main():
    args = parse_args()

    # ── validate dates ───────────────────────────────────────
    as_of        = validate_date(args.as_of,        "--as-of")
    short_expiry = validate_date(args.short_expiry, "--short-expiry")
    long_expiry  = validate_date(args.long_expiry,  "--long-expiry")

    if short_expiry >= long_expiry:
        print(f"\n[ERROR] --short-expiry ({short_expiry}) must be before"
              f" --long-expiry ({long_expiry})")
        sys.exit(1)
    if as_of > long_expiry:
        print(f"\n[WARN] --as-of ({as_of}) is after long-expiry ({long_expiry})."
              " Long leg may have expired already.")

    # ── connect ──────────────────────────────────────────────
    print("\n  Connecting via srv_mysql …")
    try:
        engine = get_engine()
        print("  Connected ✓")
    except Exception as e:
        print(f"\n[DB ERROR] {e}")
        sys.exit(1)

    # ── resolve actual DB dates (what data is available) ─────
    actual_short_dt = resolve_actual_dt(engine, short_expiry, as_of)
    actual_long_dt  = resolve_actual_dt(engine, long_expiry,  as_of)

    if not actual_short_dt:
        print(f"\n[ERROR] No data found for short expiry {short_expiry}"
              f" on or before {as_of}. Check --as-of and --short-expiry.")
        sys.exit(1)
    if not actual_long_dt:
        print(f"\n[ERROR] No data found for long expiry {long_expiry}"
              f" on or before {as_of}. Check --as-of and --long-expiry.")
        sys.exit(1)

    # ── startup summary ──────────────────────────────────────
    print(f"\n  As-of date      : {as_of}")
    print(f"  Short expiry    : {short_expiry}  (DB date: {actual_short_dt})")
    print(f"  Long  expiry    : {long_expiry}  (DB date: {actual_long_dt})")
    print(f"  Min OI          : {args.min_oi} (each leg)")
    print(f"  Min Vol         : {args.min_vol} (each leg)")
    print(f"  Min prem        : ₹{args.min_prem} (short_cls floor)")
    print(f"  Max debit       : {args.max_debit}% of short premium")

    # ── Step 1: symbols ──────────────────────────────────────
    syms = get_symbols(engine, short_expiry, as_of, args.sym)
    if not syms:
        print(f"\n  [WARN] No symbols found for {short_expiry} on/before {as_of}.")
        sys.exit(0)
    print(f"  Symbols to scan : {len(syms)}\n")

    # ── Steps 2–4: scan ──────────────────────────────────────
    t0 = datetime.now()
    ce_inc, pe_inc, all_rows = scan(
        engine, syms,
        short_expiry, long_expiry, as_of,
        args.min_oi, args.min_vol, args.min_prem, args.max_debit
    )
    elapsed = (datetime.now() - t0).total_seconds()
    print(f"  Scan done in {elapsed:.1f}s  —  "
          f"CE: {len(ce_inc)} included  |  PE: {len(pe_inc)} included")

    # ── Step 5: display ──────────────────────────────────────
    print_deals(ce_inc, "CALL", args.top, short_expiry, long_expiry)
    print_deals(pe_inc, "PUT",  args.top, short_expiry, long_expiry)

    # ── Step 6: export CSV ───────────────────────────────────
    export_csv(ce_inc, pe_inc, all_rows, short_expiry, long_expiry, as_of)

    # ── Step 7: save to DB ────────────────────────────────────
    save_to_db(engine, all_rows, short_expiry, long_expiry, as_of)

    print("\n" + "─" * 76)
    print("  COLUMN GUIDE")
    print("  " + "─" * 60)
    print("  as_of_dt      : actual DB date used (latest trading day <= --as-of)")
    print("  status        : INCLUDED = passed all gates | REJECTED = failed a gate")
    print("  reject_reason : gate that failed with actual values")
    print("  rank          : 1-based within CE/PE group by quality_score (blank=rejected)")
    print("  debit_pct     : net_debit / short_cls %  — lower is better")
    print("  efficiency    : Excellent <30% | Good <50% | Fair <75%|thin | Poor")
    print("  ppd_ratio     : short PPD / long PPD — must be > 1.0")
    print("  quality_score : rupee_liq x premium_efficiency x vol_balance")
    print("  rupee_liq_s/l : OI x price / 100K  (penny-proof depth in lakhs)")
    print("  DB table      : rctemp.fo_deals_spread")
    print("                  deleted + re-inserted on each run for same params")
    print("─" * 76 + "\n")


if __name__ == "__main__":
    main()
