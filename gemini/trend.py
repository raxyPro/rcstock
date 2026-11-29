"""trend.py - Multi-timeframe & F&O buildup trend analyzer for all F&O stocks.
Uses separate read-only connections for rcstock (market/.env) and stockdata (trade/.env).
"""
import os
import argparse
import datetime as dt
import numpy as np
import pandas as pd
import mysql.connector

BASE_DIR = r"C:\Users\Hp\Dropbox\AppDev\rcstock"
MARKET_ENV = os.path.join(BASE_DIR, "market", ".env")
TRADE_ENV = os.path.join(BASE_DIR, "trade", ".env")
WEB_ENV = os.path.join(BASE_DIR, "web", ".env")
OUTPUT_DIR = os.path.join(BASE_DIR, "gemini", "output", "fno_trend")


def load_env(filepath: str) -> dict:
    """Reads key=value pairs from .env without printing or exposing secrets."""
    cfg = {}
    if not os.path.exists(filepath):
        return cfg
    with open(filepath, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            cfg[k.strip()] = v.strip().strip('"').strip("'")
    return cfg


def get_rcstock_conn():
    """Connects to rcstock using market/.env."""
    env = load_env(MARKET_ENV)
    if not env:
        raise FileNotFoundError(f"Missing {MARKET_ENV}")
    return mysql.connector.connect(
        host=env.get("DB_HOST", "localhost"),
        port=int(env.get("DB_PORT", 3306)),
        user=env.get("DB_USER"),
        password=env.get("DB_PASS"),
        database=env.get("DB_NAME", "rcstock"),
        use_pure=True
    )


def get_stockdata_conn():
    """Connects to stockdata using trade/.env (or web/.env fallback)."""
    env = load_env(TRADE_ENV) or load_env(WEB_ENV)
    if not env:
        raise FileNotFoundError(f"Missing both {TRADE_ENV} and {WEB_ENV}")
    return mysql.connector.connect(
        host=env.get("FO_DB_HOST", env.get("DB_HOST", "localhost")),
        port=int(env.get("FO_DB_PORT", env.get("DB_PORT", 3306))),
        user=env.get("FO_DB_USER", env.get("DB_USER")),
        password=env.get("FO_DB_PASS", env.get("DB_PASS")),
        database=env.get("FO_DB_NAME", "stockdata"),
        use_pure=True
    )


def get_latest_common_date(cn_rc, cn_fo) -> str:
    """Finds the latest trade date present in both rcstock.price_daily and stockdata.tblfo."""
    cur_rc = cn_rc.cursor()
    cur_rc.execute("SELECT MAX(trade_date) FROM price_daily")
    max_rc = cur_rc.fetchone()[0]
    cur_rc.close()

    cur_fo = cn_fo.cursor()
    cur_fo.execute("SELECT MAX(dt) FROM tblfo")
    max_fo = cur_fo.fetchone()[0]
    cur_fo.close()

    if not max_rc or not max_fo:
        raise RuntimeError("Could not determine latest trade date from DB.")
    return str(min(max_rc, max_fo))


def get_fno_universe(cn_rc, cn_fo, as_of_date: str) -> pd.DataFrame:
    """Fetches active F&O equities mapped between stockdata.tblfo and rcstock.security."""
    fo_syms_df = pd.read_sql(
        "SELECT DISTINCT sym FROM tblfo WHERE dt = %s AND opt = 'XX'",
        cn_fo,
        params=[as_of_date]
    )
    if fo_syms_df.empty:
        return pd.DataFrame()

    syms = fo_syms_df["sym"].dropna().unique().tolist()
    placeholders = ",".join(["%s"] * len(syms))
    sql = f"""
        SELECT DISTINCT security_id, symbol, name, industry
        FROM security
        WHERE sec_type = 'EQ'
          AND active = 1
          AND symbol IN ({placeholders})
        ORDER BY symbol
    """
    return pd.read_sql(sql, cn_rc, params=syms)


def load_daily_batch(cn_rc, sec_ids: list, start_date: str, end_date: str) -> pd.DataFrame:
    """Loads daily OHLCV + indicators up to as_of_date (no look-ahead)."""
    placeholders = ",".join(["%s"] * len(sec_ids))
    sql = f"""
        SELECT p.security_id, p.trade_date, p.open, p.high, p.low, p.close, p.volume,
               i.sma20, i.sma50, i.sma100, i.sma200, i.rsi14
        FROM price_daily p
        LEFT JOIN indicator_daily i
          ON i.security_id = p.security_id AND i.trade_date = p.trade_date
        WHERE p.trade_date >= %s AND p.trade_date <= %s
          AND p.security_id IN ({placeholders})
        ORDER BY p.security_id, p.trade_date
    """
    df = pd.read_sql(sql, cn_rc, params=[start_date, end_date, *sec_ids])
    num_cols = ["open", "high", "low", "close", "volume", "sma20", "sma50", "sma100", "sma200", "rsi14"]
    for col in num_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def load_last_completed_weekly(cn_rc, sec_ids: list, as_of_date: str) -> pd.DataFrame:
    """Fetches last completed weekly bar strictly before Monday of as_of_date's week."""
    d_obj = dt.date.fromisoformat(as_of_date)
    monday_of_d = d_obj - dt.timedelta(days=d_obj.weekday())

    placeholders = ",".join(["%s"] * len(sec_ids))
    sql = f"""
        SELECT w.security_id, w.week_start, w.close AS wk_close, iw.sma50 AS wk_sma50, iw.rsi14 AS wk_rsi14
        FROM price_weekly w
        LEFT JOIN indicator_weekly iw
          ON iw.security_id = w.security_id AND iw.week_start = w.week_start
        INNER JOIN (
            SELECT security_id, MAX(week_start) AS max_ws
            FROM price_weekly
            WHERE week_start < %s AND security_id IN ({placeholders})
            GROUP BY security_id
        ) latest ON latest.security_id = w.security_id AND latest.max_ws = w.week_start
    """
    df = pd.read_sql(sql, cn_rc, params=[str(monday_of_d), *sec_ids])
    for col in ["wk_close", "wk_sma50", "wk_rsi14"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def load_futures_buildup(cn_fo, as_of_date: str) -> pd.DataFrame:
    """Gets current-month futures price/OI change on as_of_date from stockdata.tblfo."""
    sql = """
        SELECT f.sym AS symbol, f.expdt, f.cls AS fut_cls, f.oi AS fut_oi, f.chg_oi, f.tvol AS fut_vol
        FROM tblfo f
        INNER JOIN (
            SELECT sym, MIN(expdt) AS near_exp
            FROM tblfo
            WHERE dt = %s AND opt = 'XX' AND expdt >= %s
            GROUP BY sym
        ) m ON m.sym = f.sym AND m.near_exp = f.expdt
        WHERE f.dt = %s AND f.opt = 'XX'
    """
    df = pd.read_sql(sql, cn_fo, params=[as_of_date, as_of_date, as_of_date])
    for col in ["fut_cls", "fut_oi", "chg_oi", "fut_vol"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)
    return df


def classify_stock_trend(daily_grp: pd.DataFrame, wk_row: pd.Series | None, fut_row: pd.Series | None) -> dict:
    """Computes trend label, score, SMA distances, 20D return, and F&O buildup."""
    last = daily_grp.iloc[-1]
    prev = daily_grp.iloc[-2] if len(daily_grp) >= 2 else last
    close_20d_ago = daily_grp.iloc[-21]["close"] if len(daily_grp) >= 21 else daily_grp.iloc[0]["close"]

    c = last["close"]
    s20, s50, s200 = last["sma20"], last["sma50"], last["sma200"]
    rsi = last["rsi14"]
    chg_1d_pct = ((c - prev["close"]) / prev["close"]) * 100.0 if prev["close"] > 0 else 0.0
    ret_20d_pct = ((c - close_20d_ago) / close_20d_ago) * 100.0 if close_20d_ago > 0 else 0.0

    # Daily Trend Classification
    if pd.notna(s20) and pd.notna(s50) and pd.notna(s200):
        if c > s20 > s50 > s200 and (pd.notna(rsi) and rsi > 55):
            trend = "Strong Uptrend"
            score = 4
        elif c > s50 and c > s200:
            trend = "Uptrend"
            score = 2
        elif c < s20 < s50 < s200 and (pd.notna(rsi) and rsi < 45):
            trend = "Strong Downtrend"
            score = -4
        elif c < s50 and c < s200:
            trend = "Downtrend"
            score = -2
        elif c > s50 and c <= s200:
            trend = "Recovery / Pullback"
            score = 1
        elif c < s50 and c >= s200:
            trend = "Weakening / Correction"
            score = -1
        else:
            trend = "Sideways"
            score = 0
    else:
        trend = "Insufficient History"
        score = 0

    # Weekly Trend Confirmation (Last Completed Week)
    wk_aligned = "N/A"
    if wk_row is not None and pd.notna(wk_row.get("wk_close")) and pd.notna(wk_row.get("wk_sma50")):
        if wk_row["wk_close"] > wk_row["wk_sma50"]:
            wk_aligned = "Bullish (>Wk50)"
            if score > 0:
                score += 1
        else:
            wk_aligned = "Bearish (<Wk50)"
            if score < 0:
                score -= 1

    # F&O Futures OI Buildup
    buildup = "N/A"
    oi_chg_pct = 0.0
    if fut_row is not None and fut_row["fut_oi"] > 0:
        prev_oi = fut_row["fut_oi"] - fut_row["chg_oi"]
        oi_chg_pct = (fut_row["chg_oi"] / prev_oi * 100.0) if prev_oi > 0 else 0.0
        if chg_1d_pct > 0 and fut_row["chg_oi"] > 0:
            buildup = "Long Buildup"
        elif chg_1d_pct > 0 and fut_row["chg_oi"] < 0:
            buildup = "Short Covering"
        elif chg_1d_pct < 0 and fut_row["chg_oi"] > 0:
            buildup = "Short Buildup"
        elif chg_1d_pct < 0 and fut_row["chg_oi"] < 0:
            buildup = "Long Unwinding"
        else:
            buildup = "Neutral"

    return {
        "Close": round(c, 2),
        "1D_%": round(chg_1d_pct, 2),
        "20D_%": round(ret_20d_pct, 2),
        "SMA20": round(s20, 2) if pd.notna(s20) else np.nan,
        "SMA50": round(s50, 2) if pd.notna(s50) else np.nan,
        "SMA200": round(s200, 2) if pd.notna(s200) else np.nan,
        "Dist_SMA50_%": round(((c - s50) / s50) * 100.0, 2) if pd.notna(s50) and s50 > 0 else np.nan,
        "RSI14": round(rsi, 1) if pd.notna(rsi) else np.nan,
        "Daily_Trend": trend,
        "Weekly_Trend": wk_aligned,
        "FO_Buildup": buildup,
        "Fut_OI_Chg_%": round(oi_chg_pct, 2),
        "Trend_Score": score
    }


def main():
    parser = argparse.ArgumentParser(description="Analyze trend of all F&O stocks in rcstock.")
    parser.add_argument("--date", type=str, default=None, help="As-of date YYYY-MM-DD (default: latest DB date)")
    args = parser.parse_args()

    cn_rc = get_rcstock_conn()
    cn_fo = get_stockdata_conn()

    try:
        as_of_date = args.date if args.date else get_latest_common_date(cn_rc, cn_fo)
        d_obj = dt.date.fromisoformat(as_of_date)
        start_date = str(d_obj - dt.timedelta(days=400))

        universe = get_fno_universe(cn_rc, cn_fo, as_of_date)
        if universe.empty:
            print(f"No F&O stocks found in tblfo for {as_of_date}.")
            return

        fut_df = load_futures_buildup(cn_fo, as_of_date).set_index("symbol")

        all_rows = []
        sec_ids = universe["security_id"].tolist()
        batch_size = 50

        for i in range(0, len(sec_ids), batch_size):
            batch_ids = sec_ids[i : i + batch_size]
            daily_df = load_daily_batch(cn_rc, batch_ids, start_date, as_of_date)
            wk_df = load_last_completed_weekly(cn_rc, batch_ids, as_of_date).set_index("security_id")

            for sid, grp in daily_df.groupby("security_id"):
                if grp.empty:
                    continue
                meta = universe[universe["security_id"] == sid].iloc[0]
                sym = meta["symbol"]
                wk_row = wk_df.loc[sid] if sid in wk_df.index else None
                fut_row = fut_df.loc[sym] if sym in fut_df.index else None

                metrics = classify_stock_trend(grp, wk_row, fut_row)
                all_rows.append({
                    "Date": as_of_date,
                    "Symbol": sym,
                    "Industry": meta["industry"] if pd.notna(meta["industry"]) else "",
                    **metrics
                })

        result_df = pd.DataFrame(all_rows)
        result_df = result_df.sort_values(by=["Trend_Score", "20D_%", "RSI14"], ascending=[False, False, False])

        os.makedirs(OUTPUT_DIR, exist_ok=True)
        out_csv = os.path.join(OUTPUT_DIR, f"fno_trends_{as_of_date}.csv")
        result_df.to_csv(out_csv, index=False)

        print(f"\n=== F&O STOCK TREND ANALYSIS AS OF {as_of_date} (Total: {len(result_df)} stocks) ===")
        print("\nRegime Breakdown:")
        print(result_df["Daily_Trend"].value_counts().to_string())

        cols_show = ["Symbol", "Close", "1D_%", "20D_%", "Dist_SMA50_%", "RSI14", "Daily_Trend", "Weekly_Trend", "FO_Buildup"]
        print("\n--- TOP 15 STRONGEST UPTREND F&O STOCKS ---")
        print(result_df[cols_show].head(15).to_string(index=False))

        print("\n--- TOP 15 STRONGEST DOWNTREND F&O STOCKS ---")
        print(result_df[cols_show].tail(15).iloc[::-1].to_string(index=False))

        print(f"\nSaved full report to: {out_csv}")

    finally:
        cn_rc.close()
        cn_fo.close()


if __name__ == "__main__":
    main()