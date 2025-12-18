# =========================
# yahoo_to_sqlite.py
# =========================

import sqlite3
import pandas as pd
import srv_db_sql as sdb
import yfinance as yf
from datetime import datetime, timedelta

nifty50_symbols = [
    "RELIANCE.NS", "TCS.NS", "INFY.NS", "HDFCBANK.NS", "ICICIBANK.NS",
    "LT.NS", "SBIN.NS", "HINDUNILVR.NS", "BHARTIARTL.NS", "ITC.NS",
    "KOTAKBANK.NS", "HCLTECH.NS", "ASIANPAINT.NS", "MARUTI.NS",
    "TITAN.NS", "SUNPHARMA.NS", "WIPRO.NS", "POWERGRID.NS", "ONGC.NS",
    "AXISBANK.NS", "HDFCLIFE.NS", "JSWSTEEL.NS", "ADANIENT.NS",
    "ADANIPORTS.NS", "COALINDIA.NS", "NTPC.NS", "TATAMOTORS.NS",
    "ULTRACEMCO.NS", "BAJAJFINSV.NS", "BAJFINANCE.NS", "GRASIM.NS",
    "NESTLEIND.NS", "HEROMOTOCO.NS", "DRREDDY.NS", "UPL.NS",
    "CIPLA.NS", "HINDALCO.NS", "BRITANNIA.NS", "DIVISLAB.NS",
    "SBILIFE.NS", "EICHERMOT.NS", "SHREECEM.NS", "INDUSINDBK.NS",
    "TATACONSUM.NS", "BAJAJ-AUTO.NS", "TECHM.NS", "M&M.NS",
    "APOLLOHOSP.NS", "BPCL.NS"
]

# Indices and FX
index_symbols = {
    "NIFTY50": "^NSEI",
    "BANKNIFTY": "^NSEBANK",
    "INDIAVIX": "^INDIAVIX",
    "USDINR": "INR=X",
    "DOLLAR_INDEX": "DX-Y.NYB",
    "NIFTY_FINANCIAL_SERVICES": "^CNXFIN",
    "NIFTY_IT": "^CNXIT",
    "NIFTY_FMCG": "^CNXFMCG",
    "NIFTY_PHARMA": "^CNXPHARMA",
    "NIFTY_METAL": "^CNXMETAL",
    "NIFTY_AUTO": "^CNXAUTO",
    "NIFTY_REALTY": "^CNXREALTY",
    "NIFTY_PSU_BANK": "^CNXPSUBANK",
    "NIFTY_PRIVATE_BANK": "^NIFTYPRIVBK",
    "NIFTY_ENERGY": "^CNXENERGY",
    "NIFTY_CONSUMPTION": "^CNXCONSUM",
    "NIFTY_INFRA": "^CNXINFRA",
    "NIFTY_MEDIA": "^CNXMEDIA",
    "NIFTY_MNC": "^CNXMNC",
    "NIFTY_SERVICES": "^CNXSERVICE",
    "NIFTY_MIDCAP_50": "^NSEMDCP50",
    "NIFTY_MIDCAP_100": "^CNXMIDCAP",
    "NIFTY_SMALLCAP_100": "^CNXSC",
}


# -------------------------------------------------
# Fetch Yahoo Daily Data
# -------------------------------------------------
def getYahooData(symbol: str, period="max", start=None) -> pd.DataFrame:
    # Download safely
    try:
        if start:
            df = yf.download(symbol, start=start, auto_adjust=False, progress=False)
        else:
            df = yf.download(symbol, period=period, auto_adjust=False, progress=False)
    except Exception as e:
        print(f"[ERROR] Yahoo fetch failed for {symbol}: {e}")
        return pd.DataFrame()

    # If empty
    if df.empty:
        print(f"[WARN] No data returned for: {symbol}")
        return pd.DataFrame()

    df = df.copy().reset_index()

    # -------------------------------------------
    # FIX: Flatten MultiIndex columns if present
    # -------------------------------------------
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = ['_'.join([str(c) for c in col if c]) for col in df.columns]

    # -------------------------------------------
    # Normalize column names safely
    # -------------------------------------------
    rename_map = {}

    for col in df.columns:
        col_str = str(col).lower()

        if col_str.startswith("date"):
            rename_map[col] = "dt"
        elif col_str.startswith("open"):
            rename_map[col] = "opn"
        elif col_str.startswith("high"):
            rename_map[col] = "hgh"
        elif col_str.startswith("low"):
            rename_map[col] = "low"
        elif col_str.startswith("close"):
            rename_map[col] = "cls"
        elif col_str.startswith("adj close"):
            # ignore adj close since we prefer real close
            continue
        elif col_str.startswith("volume"):
            rename_map[col] = "vol"

    df = df.rename(columns=rename_map)

    # ------------------------------------------------------
    # Guarantee all 6 required columns always exist
    # ------------------------------------------------------
    for required in ["dt", "opn", "hgh", "low", "cls", "vol"]:
        if required not in df.columns:
            df[required] = None

    df["dt"] = pd.to_datetime(df["dt"], errors="coerce").dt.date

    # Remove invalid rows
    df = df.dropna(subset=["dt", "cls"], how="any")

    # Final uniform structure
    df = df[["dt", "opn", "hgh", "low", "cls", "vol"]]

    return df


# -------------------------------------------------
# Smart incremental loader
# -------------------------------------------------
def load_all_yahoo_data():

    DB_NAME = "nse_cash.db"
    TABLE_NAME = "tblyahoo"

    # NIFTY 50 STOCKS (current constituents)

    conn = sdb.getConn(DB_NAME)
    cur = conn.cursor()

    print("Connected to DB:", DB_NAME)

    # Table is assumed created by user
    print(f"Using existing table: {TABLE_NAME}")

    # --------------------------------------------
    # Insert function with incremental download
    # --------------------------------------------
    def insert_symbol(symbol_name, yahoo_code):

        print(f"\nProcessing {symbol_name} ({yahoo_code}) ...")

        # 1. Check last loaded date
        q = f"""
        SELECT dt FROM tblyahoo
        WHERE sym = '{symbol_name}'
        ORDER BY dt DESC
        LIMIT 1
        """
        df_last = pd.read_sql_query(q, conn)

        if df_last.empty:
            print(f"No existing data → downloading full history for {symbol_name}")
            df = getYahooData(yahoo_code, "max")
        else:
            last_dt = df_last['dt'].iloc[0]
            next_day = (pd.to_datetime(last_dt) + pd.Timedelta(days=1)).date()
            today = datetime.today().date()

            if next_day > today:
                print(f"Already up to date → skipping {symbol_name}")
                return

            print(f"Existing last date: {last_dt} | Fetching from: {next_day}")
            df = getYahooData(yahoo_code, start=str(next_day))

        if df.empty:
            print(f"Skipped {symbol_name} — no new data.")
            return

        sql = """
        INSERT OR REPLACE INTO tblyahoo
            (sym, dt, opn, hgh, low, cls, vol)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """

        # FIXED mapping—matches new getYahooData dataframe
        records = [
            (
                symbol_name,
                row.dt,
                row.opn,
                row.hgh,
                row.low,
                row.cls,
                int(row.vol) if row.vol else 0
            )
            for row in df.itertuples(index=False)
        ]

        cur.executemany(sql, records)
        conn.commit()

        print(f"Inserted/Updated {len(records)} rows for {symbol_name}")

    # --------------------------------------------
    # Load NIFTY 50 Stocks
    # --------------------------------------------
    print("\n========== LOADING NIFTY 50 STOCKS ==========")
    for sym in nifty50_symbols:
        insert_symbol(sym.replace(".NS", ""), sym)

    # --------------------------------------------
    # Load NIFTY Indices
    # --------------------------------------------
    print("\n========== LOADING INDICES & FX ==========")
    for name, symbol in index_symbols.items():
        insert_symbol(name, symbol)

    conn.close()
    print("\nAll data loaded successfully (incremental).")

import pandas as pd
import srv_db_sql as sdb


import pandas as pd
import srv_db_sql as sdb

def summarize_yahoo_table():
    DB_NAME = "nse_cash.db"
    TABLE_NAME = "tblyahoo"

    conn = sdb.getConn(DB_NAME)
    print(f"Connected to DB: {DB_NAME}")

    # =============================================================
    # 1. Prepare master symbol list (clean)
    # =============================================================
    # clean Nifty50: RELIANCE.NS → RELIANCE
    clean_nifty50 = [s.replace(".NS", "") for s in nifty50_symbols]

    # index symbol names already clean (keys)
    clean_indices = list(index_symbols.keys())

    # final expected list
    expected = sorted(set(clean_nifty50 + clean_indices))

    print(f"Total expected symbols: {len(expected)}")

    # =============================================================
    # 2. Find all symbols actually present in DB
    # =============================================================
    q = f"SELECT DISTINCT sym FROM {TABLE_NAME} ORDER BY sym;"
    df_syms = pd.read_sql_query(q, conn)

    if df_syms.empty:
        print("ERROR: tblyahoo is empty.")
        return

    available = sorted(df_syms['sym'].tolist())

    # =============================================================
    # 3. Determine missing symbols
    # =============================================================
    missing = sorted(list(set(expected) - set(available)))

    # =============================================================
    # 4. Get summary for available symbols
    # =============================================================
    summary_list = []

    for sym in available:
        q2 = f"""
            SELECT 
                sym,
                COUNT(*) AS rows_loaded,
                MIN(dt) AS start_date,
                MAX(dt) AS end_date
            FROM {TABLE_NAME}
            WHERE sym = '{sym}';
        """
        df_sum = pd.read_sql_query(q2, conn)
        summary_list.append(df_sum.iloc[0])

    summary_df = pd.DataFrame(summary_list)

    print("\n================ AVAILABLE SYMBOLS SUMMARY ================")
    print(summary_df.to_string(index=False))

    # =============================================================
    # 5. Print missing symbols
    # =============================================================
    print("\n==================== MISSING SYMBOLS ======================")
    if missing:
        for m in missing:
            print("  ✘", m)
    else:
        print("  All expected symbols are loaded.")

    print("===========================================================")

    conn.close()

    return summary_df, missing



def summarize_price_movement_split():

    DB_NAME = "nse_cash.db"
    TABLE = "tblyahoo"

    conn = sdb.getConn(DB_NAME)

    # -----------------------------------------------------------
    # Master Symbol Lists
    # -----------------------------------------------------------
    stock_list = [s.replace(".NS", "") for s in nifty50_symbols]
    index_list = list(index_symbols.keys())


    # -----------------------------------------------------------
    # Candle Pattern Detection
    # -----------------------------------------------------------
    def detect_candle_type(open_, high_, low_, close_):
        body = abs(close_ - open_)
        upper_shadow = high_ - max(open_, close_)
        lower_shadow = min(open_, close_) - low_

        total_range = high_ - low_
        if total_range == 0:
            return "DOJI"

        # Doji
        if body <= (total_range * 0.1):
            if abs(open_ - low_) <= total_range * 0.05:
                return "DRAGONFLY_DOJI"
            elif abs(open_ - high_) <= total_range * 0.05:
                return "GRAVESTONE_DOJI"
            else:
                return "DOJI"

        # Hammer / Hanging Man
        if lower_shadow >= body * 2 and upper_shadow <= body * 0.5:
            return "HAMMER" if close_ > open_ else "HANGING_MAN"

        # Shooting Star / Inverted Hammer
        if upper_shadow >= body * 2 and lower_shadow <= body * 0.5:
            return "INVERTED_HAMMER" if close_ > open_ else "SHOOTING_STAR"

        # Normal candles
        return "BULLISH" if close_ > open_ else "BEARISH"


    # -----------------------------------------------------------
    # Fetch historical data
    # -----------------------------------------------------------
    q = f"""
        SELECT sym, dt, opn, hgh, low, cls
        FROM {TABLE}
        ORDER BY sym, dt
    """
    df = pd.read_sql_query(q, conn)

    if df.empty:
        print("No data available in tblyahoo")
        return None

    df["dt"] = pd.to_datetime(df["dt"])
    df = df.sort_values(["sym", "dt"])

    results_stock = []
    results_index = []

    # -----------------------------------------------------------
    # Analyze each symbol
    # -----------------------------------------------------------
    for sym, d in df.groupby("sym"):

        d = d.sort_values("dt").reset_index(drop=True)

        if len(d) < 3:
            continue

        last_row = d.iloc[-1]
        prev_row = d.iloc[-2]

        open_ = last_row["opn"]
        high_ = last_row["hgh"]
        low_ = last_row["low"]
        close_ = last_row["cls"]

        move = high_ - low_
        perf = close_ - open_
        pct_change = round(((close_ - prev_row["cls"]) / prev_row["cls"]) * 100, 2)

        # 50 SMA
        d["sma50"] = d["cls"].rolling(50).mean()
        sma_prev = d["sma50"].iloc[-2]
        sma_curr = d["sma50"].iloc[-1]

        if pd.isna(sma_prev) or pd.isna(sma_curr):
            sma_remark = None
        else:
            if close_ > sma_curr and prev_row["cls"] <= sma_prev:
                sma_remark = "CROSSED_ABOVE"
            elif close_ < sma_curr and prev_row["cls"] >= sma_prev:
                sma_remark = "CROSSED_BELOW"
            elif close_ > sma_curr:
                sma_remark = "ABOVE_SMA"
            else:
                sma_remark = "BELOW_SMA"

        # Candle type
        candle_type = detect_candle_type(open_, high_, low_, close_)

        row = {
            "stock": sym,
            "open": open_,
            "high": high_,
            "low": low_,
            "close": close_,
            "move": move,
            "perf": perf,
            "%gl": pct_change,
            "sma_50_remark": sma_remark,
            "candle_type": candle_type
        }

        if sym in stock_list:
            results_stock.append(row)
        elif sym in index_list:
            results_index.append(row)

    conn.close()

    # -----------------------------------------------------------
    # Create final tables
    # -----------------------------------------------------------
    df_stock = pd.DataFrame(results_stock).sort_values("%gl", ascending=False).reset_index(drop=True)
    df_index = pd.DataFrame(results_index).sort_values("%gl", ascending=False).reset_index(drop=True)

    # -----------------------------------------------------------
    # Print results
    # -----------------------------------------------------------
    print("\n================ STOCK PRICE ACTION SUMMARY ================")
    print(df_stock.to_string(index=False))

    print("\n================ INDEX PRICE ACTION SUMMARY ================")
    print(df_index.to_string(index=False))

    print("============================================================")

    return {
        "stock_summary": df_stock,
        "index_summary": df_index
    }


# -------------------------------------------------
# RUN
# -------------------------------------------------
if __name__ == "__main__":
    
    #load_all_yahoo_data()         # Your existing loader
    #summarize_yahoo_table()       # Your existing summary
    summarize_price_movement_split()    # NEW PRICE ACTION SUMMARY

