"""expiry_movers.py - Calculates expiry-to-expiry Top 5 Gainers & Losers on display
and exports full ranked Nifty 50 and NSE F&O performance to separate CSVs.
"""
import os
import json
import warnings
import argparse
import pandas as pd
import mysql.connector

warnings.filterwarnings("ignore", message=".*pandas only supports SQLAlchemy connectable.*")

BASE_DIR = r"C:\Users\Hp\Dropbox\AppDev\rcstock"
MARKET_ENV = os.path.join(BASE_DIR, "market", ".env")
SYMBOLS_CFG = os.path.join(BASE_DIR, "gemini", "symbols_config.json")
OUT_DIR = r"C:\Users\Hp\Dropbox\AppDev\rcstock\gemini\output"

DEFAULT_START_DATE = "2026-10-27"  # Oct 2026 Monthly Expiry
DEFAULT_END_DATE   = "2026-11-23"  # Nov 2026 Monthly Expiry

INDEX_SYMBOLS = {
    "NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY", "NIFTYNXT50",
    "INDIAVIX", "^NSEI", "^NSEBANK"
}

FALLBACK_NIFTY50 = {
    "ADANIENT", "ADANIPORTS", "APOLLOHOSP", "ASIANPAINT", "AXISBANK",
    "BAJAJ-AUTO", "BAJFINANCE", "BAJAJFINSV", "BEL", "BHARTIARTL",
    "BPCL", "BRITANNIA", "CIPLA", "COALINDIA", "DRREDDY",
    "EICHERMOT", "ETERNAL", "GRASIM", "HCLTECH", "HDFCBANK",
    "HDFCLIFE", "HEROMOTOCO", "HINDALCO", "HINDUNILVR", "ICICIBANK",
    "INDUSINDBK", "INFY", "ITC", "JIOFIN", "JSWSTEEL",
    "KOTAKBANK", "LT", "M&M", "MARUTI", "NESTLEIND",
    "NTPC", "ONGC", "POWERGRID", "RELIANCE", "SBILIFE",
    "SBIN", "SHRIRAMFIN", "SUNPHARMA", "TATACONSUM", "TATAMOTORS",
    "TATASTEEL", "TCS", "TECHM", "TITAN", "TRENT", "ULTRACEMCO", "WIPRO"
}


def load_env(filepath: str) -> dict:
    cfg = {}
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"Missing .env file at {filepath}")
    with open(filepath, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            cfg[k.strip()] = v.strip().strip('"').strip("'")
    return cfg


def get_rcstock_conn():
    env = load_env(MARKET_ENV)
    return mysql.connector.connect(
        host=env.get("DB_HOST", "localhost"),
        port=int(env.get("DB_PORT", 3306)),
        user=env.get("DB_USER"),
        password=env.get("DB_PASS"),
        database=env.get("DB_NAME", "rcstock"),
        use_pure=True,
    )


def get_nifty50_symbols(cn) -> set[str]:
    """Resolves Nifty 50 symbols from DB column, local symbols_config.json, or fallback set."""
    cols_df = pd.read_sql("SHOW COLUMNS FROM security", cn)
    cols_df.columns = cols_df.columns.str.lower()
    cols = set(cols_df["field"].str.lower())

    for col in ("is_nifty50", "nifty50", "is_nse50"):
        if col in cols:
            df = pd.read_sql(
                f"SELECT DISTINCT UPPER(TRIM(symbol)) AS sym FROM security WHERE active = 1 AND COALESCE({col}, 0) = 1",
                cn,
            )
            syms = set(df["sym"].dropna()) - INDEX_SYMBOLS
            if len(syms) >= 45:
                return syms

    if os.path.exists(SYMBOLS_CFG):
        try:
            with open(SYMBOLS_CFG, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            raw_list = cfg.get("nse50") or cfg.get("nifty50") or []
            syms = {s.replace(".NS", "").strip().upper() for s in raw_list} - INDEX_SYMBOLS
            if len(syms) >= 45:
                return syms
        except Exception:
            pass

    return FALLBACK_NIFTY50


def get_strict_fo_symbols(cn) -> set[str]:
    """Resolves the exact set of F&O underlying equity symbols from DB metadata."""
    cols_df = pd.read_sql("SHOW COLUMNS FROM security", cn)
    cols_df.columns = cols_df.columns.str.lower()
    cols = set(cols_df["field"].str.lower())

    for flag_col in ("is_fno", "fno", "fo_flag", "is_fo"):
        if flag_col in cols:
            df = pd.read_sql(
                f"SELECT DISTINCT symbol FROM security WHERE active = 1 AND sec_type = 'EQ' AND COALESCE({flag_col}, 0) = 1",
                cn,
            )
            syms = set(df["symbol"].str.strip().str.upper()) - INDEX_SYMBOLS
            if syms:
                print(f"[Filter] Loaded {len(syms)} F&O scripts via security.{flag_col}")
                return syms

    if "lot_size" in cols:
        df = pd.read_sql(
            "SELECT DISTINCT symbol FROM security WHERE active = 1 AND sec_type = 'EQ' AND COALESCE(lot_size, 0) > 0",
            cn,
        )
        syms = set(df["symbol"].str.strip().str.upper()) - INDEX_SYMBOLS
        if syms:
            print(f"[Filter] Loaded {len(syms)} F&O scripts via security.lot_size > 0")
            return syms

    df_deriv = pd.read_sql(
        """
        SELECT DISTINCT symbol
        FROM security
        WHERE UPPER(COALESCE(sec_type, '')) IN ('FUT', 'OPT', 'FO', 'FUTSTK', 'OPTSTK')
        """,
        cn,
    )
    syms = set(df_deriv["symbol"].str.strip().str.upper()) - INDEX_SYMBOLS
    if syms:
        print(f"[Filter] Loaded {len(syms)} F&O scripts from derivative entries in security")
        return syms

    tbl_df = pd.read_sql(
        """
        SELECT table_schema, table_name, column_name
        FROM information_schema.columns
        WHERE table_schema IN ('rcstock', 'stock_fo_data')
          AND LOWER(column_name) IN ('symbol', 'underlying', 'scrip', 'stock')
          AND table_name != 'security'
        """,
        cn,
    )
    tbl_df.columns = tbl_df.columns.str.lower()

    for _, row in tbl_df.iterrows():
        t_schema, t_name, c_name = row["table_schema"], row["table_name"], row["column_name"]
        try:
            q = f"SELECT DISTINCT UPPER(TRIM(`{c_name}`)) AS sym FROM `{t_schema}`.`{t_name}` WHERE `{c_name}` IS NOT NULL"
            df_fo = pd.read_sql(q, cn)
            syms = set(df_fo["sym"].dropna()) - INDEX_SYMBOLS
            if 100 <= len(syms) <= 300:
                print(f"[Filter] Loaded {len(syms)} F&O scripts from {t_schema}.{t_name}.{c_name}")
                return syms
        except Exception:
            continue

    all_tables = pd.read_sql("SHOW TABLES", cn)
    raise RuntimeError(
        f"Could not auto-detect F&O filter.\n"
        f"security columns: {sorted(cols)}\n"
        f"rcstock tables: {all_tables.iloc[:, 0].tolist()}"
    )


def resolve_db_dates(cn, dt_col: str, req_start: str, req_end: str) -> tuple[str, str]:
    s_res = pd.read_sql(f"SELECT MAX(DATE({dt_col})) AS d FROM price_daily WHERE DATE({dt_col}) <= %s", cn, params=[req_start]).iloc[0]["d"]
    e_res = pd.read_sql(f"SELECT MAX(DATE({dt_col})) AS d FROM price_daily WHERE DATE({dt_col}) <= %s", cn, params=[req_end]).iloc[0]["d"]
    if pd.isna(s_res) or pd.isna(e_res):
        bounds = pd.read_sql(f"SELECT MIN(DATE({dt_col})) AS min_d, MAX(DATE({dt_col})) AS max_d FROM price_daily", cn).iloc[0]
        raise RuntimeError(f"Dates out of range. DB spans {bounds['min_d']} to {bounds['max_d']}.")
    return str(s_res), str(e_res)


def fetch_fo_expiry_movers(cn, req_start: str, req_end: str) -> tuple[pd.DataFrame, str, str]:
    fo_symbols = get_strict_fo_symbols(cn)

    pcols_df = pd.read_sql("SHOW COLUMNS FROM price_daily", cn)
    pcols_df.columns = pcols_df.columns.str.lower()
    pcols = set(pcols_df["field"].str.lower())
    dt_col = next((c for c in ("trade_date", "date", "bar_date", "dt") if c in pcols), None)

    actual_start, actual_end = resolve_db_dates(cn, dt_col, req_start, req_end)

    placeholders = ", ".join(["%s"] * len(fo_symbols))
    sql = f"""
        SELECT
            s.symbol AS Symbol,
            s.industry AS Industry,
            p_start.close AS Start_Close,
            p_end.close AS End_Close,
            ROUND(((p_end.close - p_start.close) / p_start.close) * 100, 2) AS Series_Pct_Chg
        FROM security s
        INNER JOIN price_daily p_start
            ON p_start.security_id = s.security_id AND DATE(p_start.{dt_col}) = %s
        INNER JOIN price_daily p_end
            ON p_end.security_id = s.security_id AND DATE(p_end.{dt_col}) = %s
        WHERE s.active = 1
          AND s.sec_type = 'EQ'
          AND UPPER(s.symbol) IN ({placeholders})
          AND p_start.close > 0
          AND p_end.close > 0
        ORDER BY Series_Pct_Chg DESC
    """
    params = [actual_start, actual_end] + sorted(fo_symbols)
    df = pd.read_sql(sql, cn, params=params)
    for col in ["Start_Close", "End_Close", "Series_Pct_Chg"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    return df, actual_start, actual_end


def print_movers_block(df: pd.DataFrame, title_prefix: str, actual_start: str, actual_end: str, top_n: int):
    print(f"\n==================================================================")
    print(f" {title_prefix} — TOP {top_n} GAINERS ({actual_start} -> {actual_end})")
    print(f"==================================================================")
    print(df.head(top_n).to_string(index=False))

    print(f"\n==================================================================")
    print(f" {title_prefix} — TOP {top_n} LOSERS ({actual_start} -> {actual_end})")
    print(f"==================================================================")
    print(df.tail(top_n).iloc[::-1].to_string(index=False))


def main():
    parser = argparse.ArgumentParser(description="NSE Nifty 50 & F&O Expiry Top 5 Gainers & Losers + CSV Export.")
    parser.add_argument("--start", type=str, default=DEFAULT_START_DATE, help="Previous expiry date YYYY-MM-DD")
    parser.add_argument("--end", type=str, default=DEFAULT_END_DATE, help="Current expiry date YYYY-MM-DD")
    parser.add_argument("--top", type=int, default=5, help="Number of top gainers/losers to display on console")
    args = parser.parse_args()

    cn = get_rcstock_conn()
    try:
        df_fo, actual_start, actual_end = fetch_fo_expiry_movers(cn, args.start, args.end)
        nifty50_syms = get_nifty50_symbols(cn)
    finally:
        cn.close()

    if actual_start != args.start or actual_end != args.end:
        print(f"[Note] Snapped to available trading dates in DB: {actual_start} -> {actual_end}")

    if df_fo.empty:
        print("No matching F&O rows returned.")
        return

    # Add Rank column for clean CSV export
    df_fo = df_fo.reset_index(drop=True)
    df_fo.insert(0, "Rank", df_fo.index + 1)

    # Nifty 50 subset with its own 1..N Rank
    df_n50 = df_fo[df_fo["Symbol"].str.upper().isin(nifty50_syms)].drop(columns=["Rank"]).reset_index(drop=True)
    df_n50.insert(0, "Rank", df_n50.index + 1)

    # Display Top 5 Gainers & Losers for both
    print_movers_block(df_n50, f"NIFTY 50 ({len(df_n50)} stocks)", actual_start, actual_end, args.top)
    print_movers_block(df_fo, f"ALL NSE F&O ({len(df_fo)} stocks)", actual_start, actual_end, args.top)

    # Save both complete ranked datasets to C:\Users\Hp\Dropbox\AppDev\rcstock\gemini\output
    os.makedirs(OUT_DIR, exist_ok=True)
    n50_csv = os.path.join(OUT_DIR, f"nifty50_expiry_movers_{actual_start}_to_{actual_end}.csv")
    fo_csv  = os.path.join(OUT_DIR, f"fo_expiry_movers_{actual_start}_to_{actual_end}.csv")

    df_n50.to_csv(n50_csv, index=False)
    df_fo.to_csv(fo_csv, index=False)

    print(f"\n[Saved] Nifty 50 full performance ({len(df_n50)} rows) -> {n50_csv}")
    print(f"[Saved] All F&O full performance ({len(df_fo)} rows)  -> {fo_csv}")


if __name__ == "__main__":
    main()