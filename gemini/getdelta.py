import os
import json
import time
from datetime import datetime, timedelta
import pandas as pd
import yfinance as yf

# ==========================================
# CONFIGURATION
# ==========================================
BASE_DIR = r"C:\Users\Hp\Dropbox\AppDev\rcstock\gemini"
CONFIG_FILE = os.path.join(BASE_DIR, "symbols_config.json")

# Set the last date already present in your base data (YYYY-MM-DD).
# The script will download everything strictly AFTER this date.
BASE_CUTOFF_DATE = "2026-11-13"

# Download flags (set True or False independently)
DOWNLOAD_DAILY = False
DOWNLOAD_HOURLY = True

# Output directories (matching getdata.py structure)
DAILY_DIR = os.path.join(BASE_DIR, "data", "daily")
HOURLY_DIR = os.path.join(BASE_DIR, "data", "hourly")

# Valid NSE hourly candle start times (excludes incomplete 15:15 candle)
VALID_HOURS = {"09:15", "10:15", "11:15", "12:15", "13:15", "14:15"}


def load_symbols(config_path):
    """Load unique symbols across all groups from symbols_config.json."""
    if not os.path.exists(config_path):
        raise FileNotFoundError(f"Config file not found: {config_path}")

    with open(config_path, "r", encoding="utf-8") as f:
        config = json.load(f)

    symbols = set()
    # Supports both {"groups": {"nse50": [...]}} and flat {"nse50": [...]} formats
    groups = config.get("groups", config)
    for group_name, sym_list in groups.items():
        if isinstance(sym_list, list):
            symbols.update(sym_list)

    return sorted(list(symbols))


def clean_yf_dataframe(df):
    """Flatten MultiIndex columns if returned by newer yfinance versions."""
    if df is None or df.empty:
        return pd.DataFrame()

    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    df = df.reset_index()
    return df


def fetch_daily_delta(symbol, start_date_str, end_date_str):
    """Fetch daily OHLCV data strictly after BASE_CUTOFF_DATE."""
    df = yf.download(
        symbol,
        start=start_date_str,
        end=end_date_str,
        interval="1d",
        progress=False,
        auto_adjust=False,
    )
    df = clean_yf_dataframe(df)
    if df.empty:
        return df

    date_col = "Date" if "Date" in df.columns else df.columns[0]
    df[date_col] = pd.to_datetime(df[date_col]).dt.tz_localize(None)

    # Strictly filter after cutoff
    cutoff_dt = pd.to_datetime(BASE_CUTOFF_DATE)
    df = df[df[date_col] > cutoff_dt].copy()
    return df


def fetch_hourly_delta(symbol, start_date_str, end_date_str):
    """Fetch 1-hour OHLCV data strictly after BASE_CUTOFF_DATE, filtered to 9:15-14:15 IST."""
    df = yf.download(
        symbol,
        start=start_date_str,
        end=end_date_str,
        interval="60m",
        progress=False,
        auto_adjust=False,
    )
    df = clean_yf_dataframe(df)
    if df.empty:
        return df

    dt_col = "Datetime" if "Datetime" in df.columns else df.columns[0]
    df[dt_col] = pd.to_datetime(df[dt_col])

    # Convert to IST if timezone-aware, then make naive for clean CSV output
    if df[dt_col].dt.tz is not None:
        df[dt_col] = df[dt_col].dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)

    # Strictly filter after cutoff date
    cutoff_dt = pd.to_datetime(BASE_CUTOFF_DATE) + timedelta(days=1)
    df = df[df[dt_col] >= cutoff_dt].copy()

    # Keep only complete hourly candles (09:15 to 14:15) for Indian equities
    if symbol.endswith(".NS") or symbol.endswith(".BO"):
        df["time_str"] = df[dt_col].dt.strftime("%H:%M")
        df = df[df["time_str"].isin(VALID_HOURS)].drop(columns=["time_str"])

    return df


def sanitize_filename(symbol):
    """Convert ticker symbol like RELIANCE.NS or GC=F into safe filename prefix."""
    return symbol.replace(".", "_").replace("=", "_").replace("^", "")


def main():
    if not DOWNLOAD_DAILY and not DOWNLOAD_HOURLY:
        print("Both DOWNLOAD_DAILY and DOWNLOAD_HOURLY are False. Nothing to do.")
        return

    if DOWNLOAD_DAILY:
        os.makedirs(DAILY_DIR, exist_ok=True)
    if DOWNLOAD_HOURLY:
        os.makedirs(HOURLY_DIR, exist_ok=True)

    cutoff_dt = datetime.strptime(BASE_CUTOFF_DATE, "%Y-%m-%d")
    start_dt = cutoff_dt + timedelta(days=1)
    # yfinance 'end' parameter is exclusive, so add 1 day to today
    end_dt = datetime.now() + timedelta(days=1)

    start_str = start_dt.strftime("%Y-%m-%d")
    end_str = end_dt.strftime("%Y-%m-%d")

    if start_dt.date() > datetime.now().date():
        print(f"Start date ({start_str}) is in the future. Nothing to download.")
        return

    symbols = load_symbols(CONFIG_FILE)
    print(f"Loaded {len(symbols)} symbols from {CONFIG_FILE}")
    print(f"Flags -> Daily: {DOWNLOAD_DAILY} | Hourly: {DOWNLOAD_HOURLY}")
    print(f"Downloading delta data from {start_str} to {datetime.now().strftime('%Y-%m-%d')}...\n")

    for idx, symbol in enumerate(symbols, start=1):
        safe_name = sanitize_filename(symbol)
        print(f"[{idx}/{len(symbols)}] Processing {symbol}...")

        # 1. Daily Delta
        if DOWNLOAD_DAILY:
            try:
                daily_df = fetch_daily_delta(symbol, start_str, end_str)
                if not daily_df.empty:
                    daily_path = os.path.join(DAILY_DIR, f"{safe_name}_daily_delta.csv")
                    daily_df.to_csv(daily_path, index=False)
                    print(f"   -> Daily delta saved: {len(daily_df)} rows ({os.path.basename(daily_path)})")
                else:
                    print("   -> Daily delta: No new rows found.")
            except Exception as e:
                print(f"   -> Daily error for {symbol}: {e}")

        # 2. Hourly Delta
        if DOWNLOAD_HOURLY:
            try:
                hourly_df = fetch_hourly_delta(symbol, start_str, end_str)
                if not hourly_df.empty:
                    hourly_path = os.path.join(HOURLY_DIR, f"{safe_name}_hourly_delta.csv")
                    hourly_df.to_csv(hourly_path, index=False)
                    print(f"   -> Hourly delta saved: {len(hourly_df)} rows ({os.path.basename(hourly_path)})")
                else:
                    print("   -> Hourly delta: No new rows found.")
            except Exception as e:
                print(f"   -> Hourly error for {symbol}: {e}")

        # Polite pause to prevent Yahoo Finance rate-limiting
        time.sleep(0.5)

    print("\nDelta download complete.")
    
if __name__ == "__main__":
        main()