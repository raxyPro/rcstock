import os
import json
import time
from datetime import datetime
import pandas as pd
import yfinance as yf

# ==============================================================================
# CONFIGURATION (Edit dates, folders & toggles here)
# ==============================================================================
CONFIG_FILE = "symbols_config.json"

# Toggle which timeframes to download
DOWNLOAD_DAILY = True
DOWNLOAD_HOURLY = False

# Parameterized Start Dates (YYYY-MM-DD)
DAILY_START_DATE = "2010-01-01"
HOURLY_START_DATE = "2026-01-01"

# Output Folders (relative to this script's directory)
DAILY_DATA_DIR = os.path.join("data", "daily")
HOURLY_DATA_DIR = os.path.join("data", "hourly")

REQUEST_DELAY_SEC = 0.6   # Polite pause between Yahoo Finance requests
# ==============================================================================


def safe_name(symbol: str) -> str:
    return symbol.replace("=", "_").replace("^", "").replace(".", "_").replace("&", "_")


def load_active_symbols(config_path: str):
    with open(config_path, "r", encoding="utf-8") as f:
        cfg = json.load(f)

    active_groups = cfg.get("active_groups", [])
    groups_map = cfg.get("groups", {})

    symbol_to_groups = {}
    ordered_symbols = []

    for grp in active_groups:
        for sym in groups_map.get(grp, []):
            if sym not in symbol_to_groups:
                symbol_to_groups[sym] = []
                ordered_symbols.append(sym)
            symbol_to_groups[sym].append(grp)

    return active_groups, ordered_symbols, symbol_to_groups


def download_timeframe(
    symbols: list,
    symbol_to_groups: dict,
    active_groups: list,
    interval: str,
    start_date: str,
    target_dir: str
):
    os.makedirs(target_dir, exist_ok=True)
    print("\n" + "=" * 80)
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Downloading {interval.upper()} data since {start_date} -> '{target_dir}'")
    print("=" * 80)

    manifest = {
        "downloaded_at_ist": datetime.now().astimezone().isoformat(),
        "interval": interval,
        "start_date": start_date,
        "active_groups": active_groups,
        "data_directory": os.path.abspath(target_dir),
        "succeeded": [],
        "failed": []
    }

    for idx, symbol in enumerate(symbols, start=1):
        s_name = safe_name(symbol)
        csv_path = os.path.join(target_dir, f"{s_name}.csv")
        try:
            df = yf.download(
                tickers=symbol,
                start=start_date,
                interval=interval,
                auto_adjust=True,
                progress=False
            )

            if df.empty:
                raise ValueError("Empty dataset returned")

            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)

            df = df[["Open", "High", "Low", "Close", "Volume"]].copy()
            df.dropna(subset=["Open", "High", "Low", "Close"], inplace=True)

            if interval == "1d":
                # Clean YYYY-MM-DD date index for daily bars
                df.index = pd.to_datetime(df.index).tz_localize(None).strftime("%Y-%m-%d")
                df.index.name = "Date"
            else:
                # Convert intraday bars to IST
                if df.index.tz is None:
                    df.index = df.index.tz_localize("UTC").tz_convert("Asia/Kolkata")
                else:
                    df.index = df.index.tz_convert("Asia/Kolkata")
                df.index.name = "Timestamp_IST"

            df.to_csv(csv_path)

            manifest["succeeded"].append({
                "symbol": symbol,
                "safe_symbol": s_name,
                "groups": symbol_to_groups[symbol],
                "rows": len(df),
                "first_bar": str(df.index[0]),
                "last_bar": str(df.index[-1]),
                "raw_csv_path": os.path.abspath(csv_path)
            })
            print(f"  [{idx}/{len(symbols)}] [OK] {symbol:<15} -> {len(df):>5} rows ({df.index[0]} to {df.index[-1]})")

        except Exception as exc:
            manifest["failed"].append({
                "symbol": symbol,
                "groups": symbol_to_groups[symbol],
                "error": str(exc)
            })
            print(f"  [{idx}/{len(symbols)}] [ERROR] {symbol:<15} -> {exc}")

        if idx < len(symbols):
            time.sleep(REQUEST_DELAY_SEC)

    manifest_path = os.path.join(target_dir, f"download_manifest_{interval}.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    print(f"\n[{interval.upper()}] Complete -> Succeeded: {len(manifest['succeeded'])} | Failed: {len(manifest['failed'])}")
    print(f"Saved in: {os.path.abspath(target_dir)}")


def download_all():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    config_path = os.path.join(base_dir, CONFIG_FILE)

    active_groups, symbols, symbol_to_groups = load_active_symbols(config_path)
    print(f"Loaded active groups: {active_groups} | Total unique symbols: {len(symbols)}")

    if DOWNLOAD_DAILY:
        download_timeframe(
            symbols=symbols,
            symbol_to_groups=symbol_to_groups,
            active_groups=active_groups,
            interval="1d",
            start_date=DAILY_START_DATE,
            target_dir=os.path.join(base_dir, DAILY_DATA_DIR)
        )

    if DOWNLOAD_HOURLY:
        download_timeframe(
            symbols=symbols,
            symbol_to_groups=symbol_to_groups,
            active_groups=active_groups,
            interval="1h",
            start_date=HOURLY_START_DATE,
            target_dir=os.path.join(base_dir, HOURLY_DATA_DIR)
        )


if __name__ == "__main__":
    download_all()