"""
rcstock_trade_scan.py - Daily Breakout Scanner (rcstock_mtf_positional_v1 / daily_breakout).

Reads Daily OHLCV from MySQL (rcstock.price_daily), evaluates 3-TF 50-SMA alignment,
RSI(14), and volume breakouts, upserts candidates into MySQL `db_scan_candidates`,
and returns rows compatible with `runprg.py` (CSV + console summary).

Usage:
    python rcstock_trade_scan.py RELIANCE
    python rcstock_trade_scan.py RELIANCE --date 2026-12-11
    python runprg.py rcstock_trade_scan.py --universe NIFTY50 --only-triggered
"""

import argparse
import math
import os
import sys
import warnings
from typing import Dict, Any, List, Optional

import mysql.connector
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore", message=".*pandas only supports SQLAlchemy.*")

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from dotenv import find_dotenv, load_dotenv

LOCAL_ENV = find_dotenv(usecwd=True) or os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
load_dotenv(LOCAL_ENV, override=True)

BASE_DIR = os.getenv("BASE_DIR", r"C:\Users\Hp\Dropbox\AppDev\rcstock").strip()
MARKET_ENV = os.getenv("MARKET_ENV", os.path.join(BASE_DIR, "market", ".env")).strip()
STRATEGY_NAME = os.getenv("STRATEGY_NAME", "rcstock_mtf_positional_v1").strip()

FNO_SECTORS: Dict[str, str] = {
    "ASHOKLEY": "Auto", "ATHERENERG": "Auto", "BAJAJ-AUTO": "Auto", "BALKRISIND": "Auto",
    "BHARATFORG": "Auto", "BOSCHLTD": "Auto", "EICHERMOT": "Auto", "EXIDEIND": "Auto",
    "FORCEMOT": "Auto", "HEROMOTOCO": "Auto", "HYUNDAI": "Auto", "M&M": "Auto",
    "MARUTI": "Auto", "MOTHERSON": "Auto", "MRF": "Auto", "SONACOMS": "Auto",
    "TIINDIA": "Auto", "TMPV": "Auto", "TVSMOTOR": "Auto", "UNOMINDA": "Auto",
    "AUBANK": "Banking", "AXISBANK": "Banking", "BANDHANBNK": "Banking", "BANKBARODA": "Banking",
    "BANKINDIA": "Banking", "CANBK": "Banking", "CUB": "Banking", "FEDERALBNK": "Banking",
    "HDFCBANK": "Banking", "ICICIBANK": "Banking", "IDFCFIRSTB": "Banking", "INDIANB": "Banking",
    "INDUSINDBK": "Banking", "KARURVYSYA": "Banking", "KOTAKBANK": "Banking", "MAHABANK": "Banking",
    "PNB": "Banking", "RBLBANK": "Banking", "SBIN": "Banking", "UNIONBANK": "Banking", "YESBANK": "Banking",
    "360ONE": "Financial Services", "ABCAPITAL": "Financial Services", "ANANDRATHI": "Financial Services",
    "ANGELONE": "Financial Services", "BAJAJFINSV": "Financial Services", "BAJFINANCE": "Financial Services",
    "BSE": "Financial Services", "CAMS": "Financial Services", "CDSL": "Financial Services",
    "CHOLAFIN": "Financial Services", "HDFCAMC": "Financial Services", "HDFCLIFE": "Financial Services",
    "HUDCO": "Financial Services", "ICICIGI": "Financial Services", "ICICIPRULI": "Financial Services",
    "IIFL": "Financial Services", "IREDA": "Financial Services", "IRFC": "Financial Services",
    "JIOFIN": "Financial Services", "KFINTECH": "Financial Services", "LICHSGFIN": "Financial Services",
    "LICI": "Financial Services", "LTF": "Financial Services", "MANAPPURAM": "Financial Services",
    "MCX": "Financial Services", "MFSL": "Financial Services", "MOTILALOFS": "Financial Services",
    "MUTHOOTFIN": "Financial Services", "NAM-INDIA": "Financial Services", "PFC": "Financial Services",
    "PNBHOUSING": "Financial Services", "POONAWALLA": "Financial Services", "RECLTD": "Financial Services",
    "SBICARD": "Financial Services", "SBILIFE": "Financial Services", "SHRIRAMFIN": "Financial Services",
    "COFORGE": "IT", "CYIENT": "IT", "HCLTECH": "IT", "INFY": "IT", "KPITTECH": "IT",
    "LTIM": "IT", "LTTS": "IT", "MPHASIS": "IT", "OFSS": "IT", "PERSISTENT": "IT",
    "TATAELXSI": "IT", "TATATECH": "IT", "TCS": "IT", "TECHM": "IT", "WIPRO": "IT",
    "DELHIVERY": "Consumer Tech", "ETERNAL": "Consumer Tech", "NAUKRI": "Consumer Tech",
    "NYKAA": "Consumer Tech", "PAYTM": "Consumer Tech", "POLICYBZR": "Consumer Tech", "SWIGGY": "Consumer Tech",
    "ALKEM": "Pharma", "AUROPHARMA": "Pharma", "BIOCON": "Pharma", "CIPLA": "Pharma",
    "DIVISLAB": "Pharma", "DRREDDY": "Pharma", "GLENMARK": "Pharma", "GRANULES": "Pharma",
    "LAURUSLABS": "Pharma", "LUPIN": "Pharma", "MANKIND": "Pharma", "SUNPHARMA": "Pharma",
    "TORNTPHARM": "Pharma", "ZYDUSLIFE": "Pharma",
    "APOLLOHOSP": "Healthcare", "FORTIS": "Healthcare", "LALPATHLAB": "Healthcare",
    "MAXHEALTH": "Healthcare", "SYNGENE": "Healthcare",
    "ABB": "Capital Goods", "AMBER": "Capital Goods", "APARINDS": "Capital Goods", "BHEL": "Capital Goods",
    "BLUESTARCO": "Capital Goods", "CGPOWER": "Capital Goods", "CUMMINSIND": "Capital Goods",
    "DIXON": "Capital Goods", "GVT&D": "Capital Goods", "HAVELLS": "Capital Goods", "KAYNES": "Capital Goods",
    "KEI": "Capital Goods", "POLYCAB": "Capital Goods", "POWERINDIA": "Capital Goods", "SIEMENS": "Capital Goods",
    "SUZLON": "Capital Goods", "SYRMA": "Capital Goods", "VOLTAS": "Capital Goods",
    "BDL": "Defence", "BEL": "Defence", "COCHINSHIP": "Defence", "DATAPATTNS": "Defence",
    "HAL": "Defence", "MAZDOCK": "Defence", "SOLARINDS": "Defence",
    "ADANIENT": "Infrastructure", "ADANIPORTS": "Infrastructure", "CONCOR": "Infrastructure",
    "GMRAIRPORT": "Infrastructure", "IRB": "Infrastructure", "LT": "Infrastructure",
    "NBCC": "Infrastructure", "NCC": "Infrastructure", "RVNL": "Infrastructure", "INDIGO": "Aviation",
    "BPCL": "Energy", "GAIL": "Energy", "HINDPETRO": "Energy", "IGL": "Energy", "IOC": "Energy",
    "MGL": "Energy", "OIL": "Energy", "ONGC": "Energy", "PETRONET": "Energy", "RELIANCE": "Energy",
    "ADANIENSOL": "Power", "ADANIGREEN": "Power", "ADANIPOWER": "Power", "CESC": "Power",
    "JSWENERGY": "Power", "NHPC": "Power", "NTPC": "Power", "POWERGRID": "Power",
    "SJVN": "Power", "TATAPOWER": "Power", "TORNTPOWER": "Power",
    "APLAPOLLO": "Metals & Mining", "COALINDIA": "Metals & Mining", "HINDALCO": "Metals & Mining",
    "HINDCOPPER": "Metals & Mining", "HINDZINC": "Metals & Mining", "JINDALSTEL": "Metals & Mining",
    "JSL": "Metals & Mining", "JSWSTEEL": "Metals & Mining", "NATIONALUM": "Metals & Mining",
    "NMDC": "Metals & Mining", "SAIL": "Metals & Mining", "TATASTEEL": "Metals & Mining", "VEDL": "Metals & Mining",
    "ACC": "Materials", "AMBUJACEM": "Materials", "ASTRAL": "Materials", "DALBHARAT": "Materials",
    "GRASIM": "Materials", "JKCEMENT": "Materials", "SHREECEM": "Materials", "SUPREMEIND": "Materials", "ULTRACEMCO": "Materials",
    "ACUTAAS": "Chemicals", "COROMANDEL": "Chemicals", "DEEPAKNTR": "Chemicals", "NAVINFLUOR": "Chemicals",
    "PIIND": "Chemicals", "SRF": "Chemicals", "TATACHEM": "Chemicals", "UPL": "Chemicals",
    "ASIANPAINT": "Consumer", "BRITANNIA": "Consumer", "COLPAL": "Consumer", "CROMPTON": "Consumer",
    "DABUR": "Consumer", "DMART": "Consumer", "GODFRYPHLP": "Consumer", "GODREJCP": "Consumer",
    "HINDUNILVR": "Consumer", "ITC": "Consumer", "JUBLFOOD": "Consumer", "KALYANKJIL": "Consumer",
    "MARICO": "Consumer", "NESTLEIND": "Consumer", "PATANJALI": "Consumer", "PIDILITIND": "Consumer",
    "TATACONSUM": "Consumer", "TITAN": "Consumer", "TRENT": "Consumer", "UNITDSPR": "Consumer",
    "VBL": "Consumer", "VMM": "Consumer", "INDHOTEL": "Hospitality", "IRCTC": "Hospitality",
    "BHARTIARTL": "Telecom", "HFCL": "Telecom", "IDEA": "Telecom", "INDUSTOWER": "Telecom", "TATACOMM": "Telecom",
    "DLF": "Realty", "GODREJPROP": "Realty", "LODHA": "Realty", "OBEROIRLTY": "Realty",
    "PHOENIXLTD": "Realty", "PRESTIGE": "Realty",
}


def load_env(filepath: str) -> dict:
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
    env = load_env(MARKET_ENV)
    return mysql.connector.connect(
        host=os.getenv("DB_HOST") or env.get("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT") or env.get("DB_PORT", 3306)),
        user=os.getenv("DB_USER") or env.get("DB_USER"),
        password=os.getenv("DB_PASS") or env.get("DB_PASS"),
        database=os.getenv("DB_NAME") or env.get("DB_NAME", "rcstock"),
        use_pure=True,
    )


def get_strategy_config(cn) -> dict:
    cur = cn.cursor(dictionary=True)
    cur.execute("SELECT * FROM db_strategy_config WHERE strategy_name = %s LIMIT 1", (STRATEGY_NAME,))
    row = cur.fetchone()
    cur.close()
    if not row:
        raise RuntimeError(f"Strategy '{STRATEGY_NAME}' not found. Run db_migrate_daily_breakout.py first.")
    return row


def get_security_meta(cn, symbol: str) -> dict:
    sql = """
        SELECT security_id, symbol, name, sec_type
        FROM security
        WHERE symbol = %s AND active = 1
        ORDER BY CASE WHEN sec_type = 'EQ' THEN 0 ELSE 1 END
        LIMIT 1
    """
    df = pd.read_sql(sql, cn, params=[symbol])
    if df.empty:
        raise ValueError(f"Active symbol '{symbol}' not found in rcstock.security")
    return df.iloc[0].to_dict()


def fetch_daily_ohlcv(cn, security_id: int, to_date: Optional[str]) -> pd.DataFrame:
    where_clauses = ["security_id = %s"]
    params: list = [security_id]
    if to_date and to_date.strip():
        where_clauses.append("trade_date <= %s")
        params.append(to_date.strip())

    sql = f"""
        SELECT trade_date, open, high, low, close, volume
        FROM price_daily
        WHERE {' AND '.join(where_clauses)}
        ORDER BY trade_date ASC
    """
    df = pd.read_sql(sql, cn, params=params)
    if df.empty:
        return df

    df["trade_date"] = pd.to_datetime(df["trade_date"])
    df.set_index("trade_date", inplace=True)
    for col in ["open", "high", "low", "close", "volume"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["volume"] = df["volume"].fillna(0)
    return df


def compute_rsi(series: pd.Series, period: int = 14) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
    avg_gain = gain.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return 100.0 - (100.0 / (1.0 + rs))


def compute_atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    high_low = df["high"] - df["low"]
    high_close = (df["high"] - df["close"].shift(1)).abs()
    low_close = (df["low"] - df["close"].shift(1)).abs()
    tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    return tr.rolling(period).mean()


def upsert_candidate_to_db(cn, cfg: dict, row: Dict[str, Any]) -> None:
    cur = cn.cursor()
    cur.execute(
        """
        INSERT INTO db_scan_candidates
            (strategy_id, scan_date, security_id, symbol, sector, exchange, scan_rank,
             tier, status, entry_min, entry_max, initial_sl, target_1, target_2,
             allocated_capital, recommended_qty, score, vol_ratio, rsi14, sma50_d)
        VALUES (%s, %s, %s, %s, %s, 'NSE', 999, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE
            tier = VALUES(tier),
            status = IF(status = 'TRIGGERED', 'TRIGGERED', VALUES(status)),
            entry_min = VALUES(entry_min),
            entry_max = VALUES(entry_max),
            initial_sl = VALUES(initial_sl),
            target_1 = VALUES(target_1),
            target_2 = VALUES(target_2),
            allocated_capital = VALUES(allocated_capital),
            recommended_qty = VALUES(recommended_qty),
            score = VALUES(score),
            vol_ratio = VALUES(vol_ratio),
            rsi14 = VALUES(rsi14),
            sma50_d = VALUES(sma50_d)
        """,
        (
            cfg["strategy_id"],
            row["Bar_Date"],
            row["_security_id"],
            row["Symbol"],
            row["Sector"],
            row["Pattern"],
            row["Status"],
            row["Entry_Min"],
            row["Entry_Max"],
            row["Stop_Loss"],
            row["Target_1"],
            row["Target_2"],
            float(cfg["capital_per_slot_inr"]),
            row["Qty"],
            row["Score"],
            row["Vol_Ratio"],
            row["RSI14"],
            row["SMA50_D"],
        ),
    )
    # Recompute scan_rank for this scan_date ordered by score DESC
    cur.execute(
        """
        UPDATE db_scan_candidates c
        JOIN (
            SELECT candidate_id, ROW_NUMBER() OVER (ORDER BY score DESC, symbol ASC) AS rnk
            FROM db_scan_candidates
            WHERE strategy_id = %s AND scan_date = %s
        ) ranked ON ranked.candidate_id = c.candidate_id
        SET c.scan_rank = ranked.rnk
        """,
        (cfg["strategy_id"], row["Bar_Date"]),
    )
    cn.commit()
    cur.close()


def analyze_symbol(
    cn,
    symbol: str,
    as_of_date: Optional[str] = None,
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
    period: Optional[str] = None,
) -> List[Dict[str, Any]]:
    eff_to = to_date or as_of_date or ""
    cfg = get_strategy_config(cn)
    meta = get_security_meta(cn, symbol)
    sym = meta["symbol"]
    sec_id = int(meta["security_id"])
    sector = FNO_SECTORS.get(sym, "Other")

    df_d = fetch_daily_ohlcv(cn, sec_id, eff_to)
    if df_d.empty or len(df_d) < 260:
        return [{
            "Symbol": sym, "Sector": sector, "Timeframe": "D", "Bar_Date": "",
            "Pattern": "None", "Status": "NO_DATA", "Triggered_Count": 0,
            "Summary": "Insufficient data (<260 bars)",
        }]

    df_d["sma50"] = df_d["close"].rolling(50).mean()
    df_d["vol_sma20"] = df_d["volume"].rolling(20).mean()
    df_d["rsi14"] = compute_rsi(df_d["close"], 14)
    df_d["atr14"] = compute_atr(df_d, 14)

    df_w = df_d.resample("W-FRI").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}
    ).dropna()
    df_w["sma50"] = df_w["close"].rolling(50).mean()

    df_m = df_d.resample("ME").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}
    ).dropna()
    df_m["sma50"] = df_m["close"].rolling(20).mean() if len(df_m) < 50 else df_m["close"].rolling(50).mean()

    last_d = df_d.iloc[-1]
    last_w = df_w.iloc[-1]
    last_m = df_m.iloc[-1]
    bar_date_str = df_d.index[-1].strftime("%Y-%m-%d")

    close = float(last_d["close"])
    sma50_d = float(last_d["sma50"])
    sma50_w = float(last_w["sma50"]) if not pd.isna(last_w["sma50"]) else 0.0
    sma50_m = float(last_m["sma50"]) if not pd.isna(last_m["sma50"]) else 0.0
    rsi_d = float(last_d["rsi14"]) if not pd.isna(last_d["rsi14"]) else 0.0
    atr_d = float(last_d["atr14"]) if not pd.isna(last_d["atr14"]) else close * 0.02
    vol_ratio = float(last_d["volume"]) / max(1.0, float(last_d["vol_sma20"])) if not pd.isna(last_d["vol_sma20"]) else 0.0

    above_d = close > sma50_d
    above_w = close > sma50_w if sma50_w > 0 else False
    above_m = close > sma50_m if sma50_m > 0 else False

    if not (above_d and above_w and above_m) or not (50.0 <= rsi_d <= 78.0):
        return [{
            "Symbol": sym, "Sector": sector, "Timeframe": "D", "Bar_Date": bar_date_str,
            "Trigger_Date": "", "Pattern": "None", "Bias": "NEUTRAL", "Status": "SKIPPED",
            "Close": round(close, 2), "Entry_Min": np.nan, "Entry_Max": np.nan,
            "Stop_Loss": np.nan, "Target_1": np.nan, "Target_2": np.nan,
            "Qty": 0, "Score": 0.0, "Vol_Ratio": round(vol_ratio, 2),
            "RSI14": round(rsi_d, 1), "SMA50_D": round(sma50_d, 2),
            "Triggered_Count": 0,
            "Summary": f"Filtered out (3-TF={above_d}/{above_w}/{above_m}, RSI={rsi_d:.1f})",
        }]

    prior_20_high = float(df_d["high"].iloc[-21:-1].max())
    prior_60_high = float(df_d["high"].iloc[-61:-1].max())
    is_breakout = (close > prior_20_high or close > prior_60_high) and vol_ratio >= 1.2
    tier = "A+ Breakout" if is_breakout else "3-TF Leader"

    dist_from_sma_pct = ((close - sma50_d) / sma50_d) * 100.0
    if dist_from_sma_pct > 10.0 or rsi_d > 72.0:
        status = "STANDBY"
        ez_min = round(close * 0.96, 1)
        ez_max = round(close * 0.985, 1)
    else:
        status = "PENDING_ENTRY"
        ez_min = round(close * 0.985, 1)
        ez_max = round(close * 1.015, 1)

    swing_low_15 = float(df_d["low"].iloc[-15:].min())
    atr_sl = close - (2.0 * atr_d)
    initial_sl = round(max(swing_low_15 * 0.99, atr_sl, sma50_d * 0.98), 1)
    if initial_sl >= ez_min:
        initial_sl = round(ez_min * 0.96, 1)

    risk_per_share = max(0.5, ez_max - initial_sl)
    target_1 = round(ez_max + (1.5 * risk_per_share), 1)
    target_2 = round(ez_max + (2.5 * risk_per_share), 1)

    alloc_cap = float(cfg["capital_per_slot_inr"])
    max_risk = float(cfg["max_risk_per_trade_inr"])
    qty = max(1, min(math.floor(alloc_cap / ez_max), math.floor(max_risk / risk_per_share)))

    score = round(
        (25.0 if tier == "A+ Breakout" else 0.0)
        + min(20.0, vol_ratio * 8.0)
        + max(0.0, 20.0 - abs(rsi_d - 62.0))
        + max(0.0, 15.0 - dist_from_sma_pct),
        2,
    )

    result_row = {
        "_security_id": sec_id,
        "Symbol": sym,
        "Sector": sector,
        "Timeframe": "D",
        "Bar_Date": bar_date_str,
        "Trigger_Date": bar_date_str,
        "Pattern": tier,
        "Bias": "LONG",
        "Status": status,
        "Close": round(close, 2),
        "Entry_Min": ez_min,
        "Entry_Max": ez_max,
        "Stop_Loss": initial_sl,
        "Target_1": target_1,
        "Target_2": target_2,
        "Qty": qty,
        "Score": score,
        "Vol_Ratio": round(vol_ratio, 2),
        "RSI14": round(rsi_d, 1),
        "SMA50_D": round(sma50_d, 2),
        "Triggered_Count": 1,
        "Summary": (
            f"{status} | {tier} | Zone {ez_min}-{ez_max} | SL {initial_sl} | "
            f"T1 {target_1} | T2 {target_2} | Qty {qty} | Score {score}"
        ),
    }

    upsert_candidate_to_db(cn, cfg, result_row)
    clean_row = {k: v for k, v in result_row.items() if not k.startswith("_")}
    return [clean_row]


def main() -> None:
    parser = argparse.ArgumentParser(description="Daily Breakout Scanner (MySQL + CSV)")
    parser.add_argument("symbol", type=str, help="Symbol (e.g., RELIANCE)")
    parser.add_argument("--date", type=str, default=None, help="As-of date YYYY-MM-DD")
    parser.add_argument("--from", dest="from_date", type=str, default=None, help="Start date YYYY-MM-DD")
    parser.add_argument("--to", dest="to_date", type=str, default=None, help="End date YYYY-MM-DD")
    parser.add_argument("--out", type=str, default="rcstock_trade_scan.csv", help="Optional CSV output")
    args = parser.parse_args()

    cn = get_rcstock_conn()
    try:
        rows = analyze_symbol(
            cn,
            args.symbol.strip().upper(),
            as_of_date=args.date,
            from_date=args.from_date,
            to_date=args.to_date,
        )
    finally:
        cn.close()

    pd.DataFrame(rows).to_csv(args.out, index=False)
    res = rows[0]
    print(f"\n=== {res['Symbol']} (As of {res['Bar_Date']}) ===")
    for k, v in res.items():
        if k not in ("Symbol", "Bar_Date", "Timeframe"):
            print(f"  {k:15s}: {v}")
    print(f"\nUpserted into MySQL `db_scan_candidates` & saved to {args.out}")


if __name__ == "__main__":
    main()