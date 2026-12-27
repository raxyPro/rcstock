"""
sma100_streak.py
Scans all active equities in MySQL `rcstock` and reports how long each stock
has stayed continuously ABOVE or BELOW its 100-day SMA (both trading bars and
calendar days since the last crossover).

Usage:
    python sma100_streak.py
    python sma100_streak.py --date 2026-12-16
    python sma100_streak.py --sma 100 --min-days 30
    python sma100_streak.py --side ABOVE --sort-by days
    python sma100_streak.py --export-csv
"""

import argparse
import os
import sys
import warnings
from typing import Optional, Tuple

import mysql.connector
import pandas as pd

warnings.filterwarnings("ignore", message=".*pandas only supports SQLAlchemy connectable.*")

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))


def load_env(filepath: str) -> dict:
    cfg = {}
    if os.path.exists(filepath):
        with open(filepath, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                if line.startswith("[") and line.endswith("]"):
                    continue
                k, v = line.split("=", 1)
                cfg[k.strip()] = v.strip().strip('"').strip("'")
    return cfg


_local = load_env(os.path.join(SCRIPT_DIR, ".env"))
BASE_DIR = (_local.get("BASE_DIR") or os.getenv("BASE_DIR", r"C:\Users\Hp\Dropbox\AppDev\rcstock")).strip()
DATA_DIR = (_local.get("DATA_DIR") or os.getenv("DATA_DIR", r"C:\Users\Hp\ramsc-od\OneDrive\Data")).strip()
MARKET_ENV = (_local.get("MARKET_ENV") or os.path.join(BASE_DIR, "market", ".env")).strip()
LIBS_ENV = (_local.get("LIBS_ENV") or os.path.join(BASE_DIR, "libs", ".env")).strip()


def get_rcstock_conn():
    merged = {**load_env(MARKET_ENV), **load_env(LIBS_ENV), **_local}
    return mysql.connector.connect(
        host=os.getenv("DB_HOST") or merged.get("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT") or merged.get("DB_PORT", 3306)),
        user=os.getenv("DB_USER") or merged.get("DB_USER"),
        password=os.getenv("DB_PASS") or merged.get("DB_PASS"),
        database=os.getenv("DB_NAME") or merged.get("DB_NAME", "rcstock"),
        use_pure=True,
    )


def resolve_daily_table(cn) -> Tuple[str, str]:
    """Auto-detects the daily OHLCV table and date column in `rcstock`."""
    cur = cn.cursor()
    try:
        preferred = (
            "price_daily", "daily_bar", "ohlcv_daily", "ohlcv_1d",
            "daily_prices", "equity_daily", "stock_daily",
        )
        cur.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = DATABASE() AND table_type = 'BASE TABLE'"
        )
        all_tables = {r[0].lower(): r[0] for r in cur.fetchall()}
        tbl = next((all_tables[p] for p in preferred if p in all_tables), None)
        if not tbl:
            raise RuntimeError("Could not find a daily OHLCV table in rcstock.")

        cur.execute(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_schema = DATABASE() AND table_name = %s",
            (tbl,),
        )
        cols = {r[0].lower(): r[0] for r in cur.fetchall()}
        dcol = next(
            (cols[c] for c in ("trade_date", "bar_date", "dt", "date", "pricedate") if c in cols),
            None,
        )
        if not dcol:
            raise RuntimeError(f"Could not detect date column in {tbl}.")
        return tbl, dcol
    finally:
        cur.close()


def calc_streak(group: pd.DataFrame, sma_period: int) -> Optional[dict]:
    g = group.sort_values("date").reset_index(drop=True)
    if len(g) < sma_period:
        return None

    g["sma"] = g["close"].rolling(window=sma_period).mean()
    valid = g.dropna(subset=["sma"]).reset_index(drop=True)
    if valid.empty:
        return None

    above_flags = (valid["close"] >= valid["sma"]).tolist()
    current_state = above_flags[-1]  # True = ABOVE, False = BELOW

    # Walk backward from the latest bar until the state flips
    cross_idx = 0
    for i in range(len(above_flags) - 1, -1, -1):
        if above_flags[i] != current_state:
            cross_idx = i + 1
            break

    bars_count = len(valid) - cross_idx
    cross_date = pd.to_datetime(valid.loc[cross_idx, "date"]).date()
    latest_date = pd.to_datetime(valid.iloc[-1]["date"]).date()
    calendar_days = (latest_date - cross_date).days

    latest_close = float(valid.iloc[-1]["close"])
    latest_sma = float(valid.iloc[-1]["sma"])
    cross_close = float(valid.loc[cross_idx, "close"])
    dist_pct = ((latest_close - latest_sma) / latest_sma) * 100.0 if latest_sma else 0.0
    move_since_cross_pct = ((latest_close - cross_close) / cross_close) * 100.0 if cross_close else 0.0

    # Was the entire available history on the same side (no flip seen)?
    no_flip_in_window = (cross_idx == 0)

    return {
        "Symbol": valid.iloc[-1]["symbol"],
        "Side": "ABOVE" if current_state else "BELOW",
        "Bars_Since_Cross": bars_count,
        "Calendar_Days": calendar_days,
        "Cross_Date": f"{cross_date}{'+' if no_flip_in_window else ''}",
        "Latest_Date": str(latest_date),
        "Close": round(latest_close, 2),
        f"SMA{sma_period}": round(latest_sma, 2),
        "Dist_SMA_Pct": round(dist_pct, 2),
        "Move_Since_Cross_Pct": round(move_since_cross_pct, 2),
    }


def main():
    parser = argparse.ArgumentParser(description="Find how long each stock has been above/below its 100-SMA.")
    parser.add_argument("--sma", type=int, default=100, help="SMA period (default: 100)")
    parser.add_argument("--date", type=str, default=None, help="As-of date YYYY-MM-DD (default: latest in DB)")
    parser.add_argument("--lookback-days", type=int, default=750, help="Calendar days of history to load (default: 750)")
    parser.add_argument("--side", choices=["ABOVE", "BELOW", "ALL"], default="ALL", help="Filter by side")
    parser.add_argument("--min-days", type=int, default=0, help="Only show streaks >= N calendar days")
    parser.add_argument("--sort-by", choices=["days", "bars", "dist", "symbol"], default="days", help="Sort order")
    parser.add_argument("--top", type=int, default=50, help="Number of rows to print in console (default: 50)")
    parser.add_argument("--export-csv", action="store_true", help="Save full scan to CSV in DATA_DIR\\output\\batch")
    args = parser.parse_args()

    cn = get_rcstock_conn()
    try:
        tbl, dcol = resolve_daily_table(cn)
        print(f"Scanning table `{tbl}` (date col `{dcol}`) | SMA: {args.sma} | Lookback: {args.lookback_days}d ...")

        date_filter = f"AND p.{dcol} <= %s" if args.date else ""
        params = [args.date] if args.date else []
        cutoff_sql = (
            f"DATE_SUB(%s, INTERVAL {args.lookback_days} DAY)"
            if args.date
            else f"DATE_SUB((SELECT MAX({dcol}) FROM {tbl}), INTERVAL {args.lookback_days} DAY)"
        )
        if args.date:
            params = [args.date, args.date]

        sql = f"""
            SELECT s.symbol, p.{dcol} AS date, p.close
            FROM {tbl} p
            JOIN security s ON s.security_id = p.security_id
            WHERE s.active = 1
              AND s.sec_type = 'EQ'
              AND p.{dcol} >= {cutoff_sql}
              {date_filter}
            ORDER BY s.symbol, p.{dcol}
        """
        df = pd.read_sql(sql, cn, params=params)
    finally:
        cn.close()

    if df.empty:
        print("No price data found.")
        return

    df["close"] = pd.to_numeric(df["close"], errors="coerce")
    df = df.dropna(subset=["close"])

    results = []
    for _, grp in df.groupby("symbol", sort=False):
        row = calc_streak(grp, args.sma)
        if row:
            results.append(row)

    if not results:
        print(f"No symbols had at least {args.sma} bars of history.")
        return

    out = pd.DataFrame(results)
    if args.side != "ALL":
        out = out[out["Side"] == args.side].copy()
    if args.min_days > 0:
        out = out[out["Calendar_Days"] >= args.min_days].copy()

    sort_map = {
        "days": ("Calendar_Days", False),
        "bars": ("Bars_Since_Cross", False),
        "dist": ("Dist_SMA_Pct", False),
        "symbol": ("Symbol", True),
    }
    col, asc = sort_map[args.sort_by]
    out = out.sort_values(by=[col, "Symbol"], ascending=[asc, True]).reset_index(drop=True)

    above_cnt = int((out["Side"] == "ABOVE").sum())
    below_cnt = int((out["Side"] == "BELOW").sum())
    stamp = args.date or str(out["Latest_Date"].iloc[0])

    print(f"\n=== SMA-{args.sma} STREAK SCAN [{stamp}] | Total: {len(out)} (ABOVE: {above_cnt}, BELOW: {below_cnt}) ===")
    print(out.head(args.top).to_string(index=False))

    if args.export_csv or len(out) > args.top:
        out_dir = os.path.join(DATA_DIR, "output", "batch") if os.path.isdir(DATA_DIR) else SCRIPT_DIR
        os.makedirs(out_dir, exist_ok=True)
        out_csv = os.path.join(out_dir, f"sma{args.sma}_streak_{stamp}.csv")
        out.to_csv(out_csv, index=False)
        print(f"\nFull CSV saved to: {out_csv}")


if __name__ == "__main__":
    main()
