"""
d100sma_trading.py
Daily & 4-Hour 100-SMA Paper-Trading, EOD Scanner & Mobile Push Alert Bot.

Compatible with:
1. Live / Intraday Loop & Single Scan (Zerodha Kite Connect):
       python d100sma_trading.py              # diagnostics, then run every 15 min
       python d100sma_trading.py --check      # diagnostics only
       python d100sma_trading.py --skip-check # skip diagnostics
       python d100sma_trading.py --once       # run a single live scan cycle immediately

2. EOD Actionable Scanner Mode (MySQL `rcstock` or Kite fallback):
       python d100sma_trading.py --eod
       python d100sma_trading.py --eod --universe FNO
       python d100sma_trading.py --eod --date 2026-12-16 --only-triggered

3. Batch Runner (`runprg.py`) Integration:
       python runprg.py d100sma_trading.py --universe FNO --only-triggered
       python runprg.py d100sma_trading.py --universe NIFTY50 --date 2026-12-16 --only-triggered
   Exposes `analyze_symbol(cn, symbol, as_of_date=None, from_date=None, to_date=None, period=None, include_partial=False) -> list[dict]`
   reading historical OHLCV from MySQL `rcstock` (`price_daily` / `price_intraday` or `security`)
   and merging per-symbol instructions (`resistance`, `support`, `avoid`, `alert_only_resistance`, `comment`)
   from `d100sma_trading.json`.
"""

import argparse
import json
import logging
import math
import os
import platform
import socket
import sys
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import mysql.connector
import numpy as np
import pandas as pd
import requests
from kiteconnect import KiteConnect


# ---------------------------------------------------------------------- ENV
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
                val = v.strip().strip('"').strip("'")
                if val != "...":
                    cfg[k.strip()] = val
    return cfg


SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
LOCAL_ENV = os.path.join(SCRIPT_DIR, ".env")
_local_boot = load_env(LOCAL_ENV)

BASE_DIR = (
    _local_boot.get("BASE_DIR")
    or os.getenv("BASE_DIR", r"C:\Users\Hp\Dropbox\AppDev\rcstock")
).strip()
DATA_DIR = (
    _local_boot.get("DATA_DIR")
    or os.getenv("DATA_DIR", r"C:\Users\Hp\ramsc-od\OneDrive\Data")
).strip()

MARKET_ENV = (
    _local_boot.get("MARKET_ENV")
    or os.getenv("MARKET_ENV", os.path.join(BASE_DIR, "market", ".env"))
).strip()
LIBS_ENV = (
    _local_boot.get("LIBS_ENV")
    or os.getenv("LIBS_ENV", os.path.join(BASE_DIR, "libs", ".env"))
).strip()
BROKER_SESSION_KEY = (
    _local_boot.get("BROKER_SESSION_KEY")
    or os.getenv("BROKER_SESSION_KEY", "zerodha-rax")
).strip()


def _resolve_broker_session_path() -> str:
    explicit = (_local_boot.get("BROKER_SESSION") or os.getenv("BROKER_SESSION", "")).strip()
    if explicit and os.path.exists(explicit):
        return explicit

    candidates = [
        os.path.join(BASE_DIR, "libs", "broker_session.json"),
        os.path.join(BASE_DIR, "broker_session.json"),
        os.path.join(BASE_DIR, "market", "broker_session.json"),
        os.path.join(BASE_DIR, "autotrade", "broker_session.json"),
        os.path.join(SCRIPT_DIR, "broker_session.json"),
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    return explicit or candidates[0]


def _resolve_config_file() -> str:
    explicit = (_local_boot.get("D100_CONFIG_FILE") or os.getenv("D100_CONFIG_FILE", "")).strip()
    if explicit:
        return explicit
    for candidate in (
        os.path.join(SCRIPT_DIR, "d100sma_trading.json"),
        os.path.join(BASE_DIR, "d100sma_trading.json"),
        os.path.join(BASE_DIR, "market", "d100sma_trading.json"),
        os.path.join(SCRIPT_DIR, "h100sma_trading.json"),
    ):
        if os.path.exists(candidate):
            return candidate
    return os.path.join(SCRIPT_DIR, "d100sma_trading.json")


def _resolve_ledger_file() -> str:
    explicit = (_local_boot.get("D100_LEDGER_FILE") or os.getenv("D100_LEDGER_FILE", "")).strip()
    if explicit:
        return explicit
    local_ledger = os.path.join(SCRIPT_DIR, "d100sma_paper_ledger.json")
    if os.path.exists(local_ledger):
        return local_ledger
    if DATA_DIR and os.path.isdir(DATA_DIR):
        return os.path.join(DATA_DIR, "d100sma_paper_ledger.json")
    return local_ledger


def _resolve_log_file() -> str:
    explicit = (_local_boot.get("D100_LOG_FILE") or os.getenv("D100_LOG_FILE", "")).strip()
    if explicit:
        return explicit
    if DATA_DIR and os.path.isdir(DATA_DIR):
        log_dir = os.path.join(DATA_DIR, "logs")
        os.makedirs(log_dir, exist_ok=True)
        return os.path.join(log_dir, "d100sma_trading.log")
    return os.path.join(SCRIPT_DIR, "d100sma_trading.log")


BROKER_SESSION = _resolve_broker_session_path()
CONFIG_FILE = _resolve_config_file()
LEDGER_FILE = _resolve_ledger_file()
LOG_FILE = _resolve_log_file()

try:
    from zoneinfo import ZoneInfo
    IST = ZoneInfo("Asia/Kolkata")
except Exception:
    IST = timezone(timedelta(hours=5, minutes=30), "IST")


def now_ist() -> datetime:
    return datetime.now(IST)


try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger("d100sma_trading")


def _mask_secret(val: str, visible: int = 4) -> str:
    if not val:
        return "<EMPTY>"
    if len(val) <= visible * 2:
        return "*" * len(val)
    return f"{val[:visible]}...{val[-visible:]} (len={len(val)})"


def load_zerodha_session(session_file: str, session_key: str = BROKER_SESSION_KEY) -> Dict[str, Any]:
    """Reads the Zerodha session block (e.g., 'zerodha-rax') from broker_session.json."""
    if not os.path.exists(session_file):
        return {}
    try:
        with open(session_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        entry = data.get(session_key, {})
        return entry if isinstance(entry, dict) else {}
    except Exception as e:
        logger.error(f"Failed reading {session_file}: {e}")
        return {}


def load_symbol_overrides(config_path: str = CONFIG_FILE) -> Tuple[Dict[str, Any], Dict[str, Dict[str, Any]]]:
    """Loads global config and a symbol-keyed map of custom instructions from d100sma_trading.json."""
    if not os.path.exists(config_path):
        return {}, {}
    with open(config_path, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    sym_map: Dict[str, Dict[str, Any]] = {}
    for item in cfg.get("stocks", []):
        sym = str(item.get("symbol", "")).strip().upper()
        if sym:
            sym_map[sym] = item
    return cfg, sym_map


def get_rcstock_db_conn():
    """Connects to MySQL rcstock using MARKET_ENV / LIBS_ENV / LOCAL_ENV."""
    merged = {**load_env(MARKET_ENV), **load_env(LIBS_ENV), **_local_boot}
    return mysql.connector.connect(
        host=os.getenv("DB_HOST") or merged.get("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT") or merged.get("DB_PORT", 3306)),
        user=os.getenv("DB_USER") or merged.get("DB_USER"),
        password=os.getenv("DB_PASS") or merged.get("DB_PASS"),
        database=os.getenv("DB_NAME") or merged.get("DB_NAME", "rcstock"),
        use_pure=True,
    )


# ==============================================================================
# PURE INDICATOR & SIGNAL ENGINE (SHARED BY LIVE BOT, EOD MODE & runprg.py)
# ==============================================================================
def compute_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
    avg_gain = gain.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return 100.0 - (100.0 / (1.0 + rs))


def enrich_ohlcv_indicators(df: pd.DataFrame, sma_period: int = 100, rsi_period: int = 14) -> pd.DataFrame:
    out = df.copy()
    for col in ("open", "high", "low", "close", "volume"):
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce")
        else:
            out[col] = 0.0
    out["sma100"] = out["close"].rolling(window=sma_period).mean()
    out["rsi14"] = compute_rsi(out["close"], period=rsi_period)
    out["vol_sma20"] = out["volume"].rolling(window=20).mean()
    out["bar_range"] = (out["high"] - out["low"]).clip(lower=0.01)
    out["avg_range20"] = out["bar_range"].rolling(window=20).mean()
    tr = pd.concat(
        [
            out["high"] - out["low"],
            (out["high"] - out["close"].shift(1)).abs(),
            (out["low"] - out["close"].shift(1)).abs(),
        ],
        axis=1,
    ).max(axis=1)
    out["atr14"] = tr.rolling(window=14).mean()
    return out


def resample_1h_to_4h(df_1h: pd.DataFrame) -> pd.DataFrame:
    tmp = df_1h.copy()
    tmp["dt"] = pd.to_datetime(tmp["date"])
    tmp = tmp.sort_values("dt").drop_duplicates(subset=["dt"]).set_index("dt")
    df_4h = (
        tmp.resample("4h", offset="1h")
        .agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"})
        .dropna(subset=["open", "close"])
        .reset_index()
        .rename(columns={"dt": "date"})
    )
    return df_4h


def evaluate_timeframe_df(
    tf_label: str,
    df: pd.DataFrame,
    stock_cfg: Dict[str, Any],
    global_cfg: Dict[str, Any],
    ltp_override: Optional[float] = None,
) -> Dict[str, Any]:
    """Evaluates all D100/4H 100-SMA rules on an enriched OHLCV DataFrame."""
    sma_period = int(global_cfg.get("sma_period", 100))
    if df is None or len(df) < sma_period + 5:
        return {}

    sym = str(stock_cfg.get("resolved_symbol", stock_cfg.get("symbol", ""))).strip().upper()
    comment = str(stock_cfg.get("comment", "")).strip()

    default_lookback = 84 if tf_label == "1D" else min(168, len(df) - 2)
    lookback_bars = int(global_cfg.get(f"sr_4m_bars_{tf_label.lower()}", default_lookback))
    lookback_bars = max(20, min(lookback_bars, len(df) - 2))

    touch_tol_pct = float(global_cfg.get("sma_touch_tolerance_pct", 0.45)) / 100.0
    breakout_buf_pct = float(global_cfg.get("sma_breakout_buffer_pct", 0.60)) / 100.0

    curr = df.iloc[-1]
    prev = df.iloc[-2]
    hist_window = df.iloc[-(lookback_bars + 1):-1]

    if pd.isna(curr["sma100"]) or pd.isna(prev["sma100"]):
        return {}

    sma100 = float(curr["sma100"])
    prev_sma100 = float(prev["sma100"])
    slope_ref_idx = max(0, len(df) - 11)
    sma100_10_ago = (
        float(df.iloc[slope_ref_idx]["sma100"])
        if not pd.isna(df.iloc[slope_ref_idx]["sma100"])
        else prev_sma100
    )
    sma_slope_pct = ((sma100 - sma100_10_ago) / sma100_10_ago) * 100.0 if sma100_10_ago > 0 else 0.0

    rsi14 = float(curr["rsi14"]) if not pd.isna(curr["rsi14"]) else 50.0
    vol_curr = float(curr["volume"])
    vol_avg = (
        float(curr["vol_sma20"])
        if not pd.isna(curr["vol_sma20"]) and curr["vol_sma20"] > 0
        else max(1.0, vol_curr)
    )
    vol_ratio = round(vol_curr / vol_avg, 2)
    atr14 = float(curr["atr14"]) if ("atr14" in curr and not pd.isna(curr["atr14"])) else (sma100 * 0.015)

    c_open = float(curr["open"])
    c_close = float(ltp_override) if ltp_override is not None else float(curr["close"])
    c_high = max(float(curr["high"]), c_close)
    c_low = min(float(curr["low"]), c_close)
    bar_date = str(curr["date"])[:19]

    candle_range = max(0.05, c_high - c_low)
    candle_body = abs(c_close - c_open)
    body_ratio = candle_body / candle_range
    avg_range = (
        float(curr["avg_range20"])
        if not pd.isna(curr["avg_range20"]) and curr["avg_range20"] > 0
        else candle_range
    )
    range_expansion = candle_range / avg_range

    avoid_narrow = bool(stock_cfg.get("avoid_narrow_range", False))
    min_body = 0.50 if avoid_narrow else 0.45
    min_rexp = 0.95 if avoid_narrow else 0.80
    decisive_bull_candle = (c_close > c_open) and (body_ratio >= min_body) and (range_expansion >= min_rexp)
    decisive_bear_candle = (c_close < c_open) and (body_ratio >= min_body) and (range_expansion >= min_rexp)

    auto_res_4m = float(hist_window["high"].max())
    auto_sup_4m = float(hist_window["low"].min())
    has_manual_res = stock_cfg.get("resistance") is not None
    has_manual_sup = stock_cfg.get("support") is not None
    res_4m = float(stock_cfg["resistance"]) if has_manual_res else auto_res_4m
    sup_4m = float(stock_cfg["support"]) if has_manual_sup else auto_sup_4m
    res_label = "Manual Resistance" if has_manual_res else "4M+ Resistance"
    sup_label = "Manual Support" if has_manual_sup else "4M+ Support"

    sma_diff_pct = ((c_close - sma100) / sma100) * 100.0
    sma_pos = f"{'ABOVE' if c_close >= sma100 else 'BELOW'} 100-SMA ({sma_diff_pct:+.2f}%, slope {sma_slope_pct:+.2f}%)"
    rsi_state = (
        f"Bullish ({rsi14:.1f})" if rsi14 >= 58 else (f"Bearish ({rsi14:.1f})" if rsi14 <= 42 else f"Neutral ({rsi14:.1f})")
    )
    vol_state = (
        "N/A (Index)"
        if vol_curr == 0
        else (f"High ({vol_ratio:.2f}x)" if vol_ratio >= 1.25 else f"Normal ({vol_ratio:.2f}x)")
    )
    vol_confirmed = True if vol_curr == 0 else (vol_ratio >= 1.1)
    note_suffix = f"\nNote: {comment}" if comment else ""

    signals: List[Dict[str, Any]] = []

    # 1A. Taking out 4+ month / manual resistance while above 100-SMA
    if c_close > res_4m and float(prev["close"]) <= res_4m and c_close > sma100:
        if decisive_bull_candle and rsi14 >= 52.0:
            code = "MANUAL_RES_BREAKUP" if has_manual_res else "RES_4M_BREAKUP"
            tag = "CONFIRMED" if vol_confirmed else "BREAKOUT"
            signals.append({
                "code": code,
                "tf": tf_label,
                "direction": "LONG",
                "trigger_level": round(res_4m, 2),
                "title": f"[{tf_label}] {sym}: {res_label} Breakout ({tag})",
                "detail": (
                    f"Close/LTP ₹{c_close:.2f} broke {res_label} ₹{res_4m:.2f} "
                    f"(body {body_ratio:.0%}, range {range_expansion:.2f}x)\n"
                    f"100-SMA (₹{sma100:.2f}): {sma_pos}\n"
                    f"RSI(14): {rsi_state} | Vol: {vol_state}{note_suffix}"
                ),
            })

    # 1B. Taking out 4+ month / manual support while below 100-SMA
    if c_close < sup_4m and float(prev["close"]) >= sup_4m and c_close < sma100:
        if decisive_bear_candle and rsi14 <= 48.0:
            tag = "CONFIRMED" if vol_confirmed else "BREAKDOWN"
            signals.append({
                "code": "SUP_4M_BREAKDOWN",
                "tf": tf_label,
                "direction": "SHORT",
                "trigger_level": round(sup_4m, 2),
                "title": f"[{tf_label}] {sym}: {sup_label} Breakdown ({tag})",
                "detail": (
                    f"Close/LTP ₹{c_close:.2f} took out {sup_label} ₹{sup_4m:.2f}\n"
                    f"100-SMA (₹{sma100:.2f}): {sma_pos}\n"
                    f"RSI(14): {rsi_state} | Vol: {vol_state}{note_suffix}"
                ),
            })

    # 2A & 2B. Taking Support / Resistance on 100-SMA
    body_low = min(c_open, c_close)
    body_high = max(c_open, c_close)
    lower_shadow = body_low - c_low
    upper_shadow = c_high - body_high
    is_green = c_close > c_open
    is_red = c_close < c_open
    near_band = sma100 * touch_tol_pct
    is_spinning_top = (body_ratio <= 0.35) and (lower_shadow >= 0.28 * candle_range) and (upper_shadow >= 0.28 * candle_range)

    prior_above_sma = (df.iloc[-6:-1]["close"] > df.iloc[-6:-1]["sma100"]).sum() >= 3
    touched_support_sma = (c_low <= sma100 + near_band) and (c_close >= sma100 - near_band * 0.4)
    bullish_wick = lower_shadow >= (0.38 * candle_range)
    if (
        prior_above_sma
        and touched_support_sma
        and (bullish_wick or is_green or is_spinning_top)
        and sma_slope_pct >= -0.05
        and rsi14 >= 48.0
    ):
        if is_spinning_top:
            pattern = "Spinning Top Rejection on 100-SMA"
        elif bullish_wick and is_green:
            pattern = "Lower Wick Rejection + Green"
        elif bullish_wick:
            pattern = "Lower Wick Rejection"
        else:
            pattern = "Green Bounce on 100-SMA"

        signals.append({
            "code": "SMA100_SUPPORT_BOUNCE",
            "tf": tf_label,
            "direction": "LONG",
            "trigger_level": round(sma100, 2),
            "title": f"[{tf_label}] {sym}: Taking Support on 100-SMA",
            "detail": (
                f"Pattern: {pattern} at ₹{sma100:.2f}\n"
                f"Bar O:{c_open:.2f} H:{c_high:.2f} L:{c_low:.2f} C:{c_close:.2f}\n"
                f"RSI(14): {rsi_state} | Vol: {vol_state}{note_suffix}"
            ),
        })

    prior_below_sma = (df.iloc[-6:-1]["close"] < df.iloc[-6:-1]["sma100"]).sum() >= 3
    touched_res_sma = (c_high >= sma100 - near_band) and (c_close <= sma100 + near_band * 0.4)
    bearish_wick = upper_shadow >= (0.38 * candle_range)
    if prior_below_sma and touched_res_sma and (bearish_wick or is_red) and rsi14 <= 52.0:
        pattern = (
            "Upper Wick Rejection + Red"
            if (bearish_wick and is_red)
            else ("Upper Wick Rejection" if bearish_wick else "Red Rejection at 100-SMA")
        )
        signals.append({
            "code": "SMA100_RESISTANCE_REJECT",
            "tf": tf_label,
            "direction": "SHORT",
            "trigger_level": round(sma100, 2),
            "title": f"[{tf_label}] {sym}: Taking Resistance at 100-SMA",
            "detail": (
                f"Pattern: {pattern} at ₹{sma100:.2f}\n"
                f"Bar O:{c_open:.2f} H:{c_high:.2f} L:{c_low:.2f} C:{c_close:.2f}\n"
                f"RSI(14): {rsi_state} | Vol: {vol_state}{note_suffix}"
            ),
        })

    # 3. Staying Cleanly Below 100-SMA and Giving Breakout Above It
    base_window = df.iloc[-22:-1].dropna(subset=["sma100"])
    clean_below_ratio = float((base_window["close"] < base_window["sma100"]).mean()) if len(base_window) >= 15 else 0.0
    broke_above_sma = (c_close >= sma100 * (1.0 + breakout_buf_pct)) and (float(prev["close"]) <= prev_sma100 * 1.003)
    if clean_below_ratio >= 0.85 and broke_above_sma and decisive_bull_candle and rsi14 >= 50.0:
        signals.append({
            "code": "CLEAN_BASE_BELOW_BREAKOUT",
            "tf": tf_label,
            "direction": "LONG",
            "trigger_level": round(sma100, 2),
            "title": f"[{tf_label}] {sym}: Clean Below-100SMA Base Breakout",
            "detail": (
                f"Stayed below 100-SMA ({clean_below_ratio * 100:.0f}% of last 21 bars), broke ₹{sma100:.2f} -> ₹{c_close:.2f}\n"
                f"RSI(14): {rsi_state} | Vol: {vol_state}{note_suffix}"
            ),
        })

    # 4. 100-SMA Slope Upward, Briefly Below 100-SMA, Then Breakout Reclaim
    recent_12 = df.iloc[-13:-1].dropna(subset=["sma100"])
    bars_below_recent = int((recent_12["close"] < recent_12["sma100"]).sum()) if len(recent_12) >= 8 else 0
    was_above_before_dip = (
        bool((df.iloc[-25:-13]["close"] > df.iloc[-25:-13]["sma100"]).mean() >= 0.70)
        if len(df) >= 26
        else False
    )
    reclaim_breakout = (c_close >= sma100 * (1.0 + breakout_buf_pct * 0.5)) and (float(prev["close"]) <= prev_sma100 * 1.002)
    if sma_slope_pct > 0.15 and was_above_before_dip and (1 <= bars_below_recent <= 6) and reclaim_breakout and is_green and rsi14 >= 50.0:
        signals.append({
            "code": "UPWARD_SMA_DIP_RECLAIM",
            "tf": tf_label,
            "direction": "LONG",
            "trigger_level": round(sma100, 2),
            "title": f"[{tf_label}] {sym}: Upward 100-SMA Dip & Reclaim Breakout",
            "detail": (
                f"100-SMA sloping up ({sma_slope_pct:+.2f}%), dipped below ({bars_below_recent} bars), reclaimed ₹{c_close:.2f} > ₹{sma100:.2f}\n"
                f"RSI(14): {rsi_state} | Vol: {vol_state}{note_suffix}"
            ),
        })

    return {
        "tf": tf_label,
        "bar_date": bar_date,
        "close": round(c_close, 2),
        "sma100": round(sma100, 2),
        "sma_diff_pct": round(sma_diff_pct, 2),
        "sma_slope_pct": round(sma_slope_pct, 2),
        "rsi14": round(rsi14, 1),
        "vol_ratio": vol_ratio,
        "atr14": round(atr14, 2),
        "sup_4m": round(sup_4m, 2),
        "res_4m": round(res_4m, 2),
        "has_manual_res": has_manual_res,
        "signals": signals,
    }


def apply_mtf_quality_filter(
    sym: str,
    close_price: float,
    res_1d: Dict[str, Any],
    res_4h: Dict[str, Any],
    signals: List[Dict[str, Any]],
    stock_cfg: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """Cross-timeframe filter rejecting weak/failing setups (e.g., ADANIPORTS or ASTERDM avoid)."""
    if not signals:
        return []
    stock_cfg = stock_cfg or {}
    if stock_cfg.get("avoid") is True:
        return []

    filtered: List[Dict[str, Any]] = []
    d1_sma = res_1d.get("sma100")
    d1_rsi = res_1d.get("rsi14")
    d1_slope = res_1d.get("sma_slope_pct", 0.0)
    h4_sma = res_4h.get("sma100")

    for sig in signals:
        direction = sig["direction"]
        if direction == "LONG":
            if h4_sma is not None and close_price < float(h4_sma):
                continue
            if d1_rsi is not None and float(d1_rsi) < 48.0:
                continue
            if d1_slope < -0.10:
                continue
        elif direction == "SHORT":
            if d1_sma is not None and close_price > float(d1_sma):
                continue
            if d1_rsi is not None and float(d1_rsi) > 52.0:
                continue
        filtered.append(sig)
    return filtered


# ==============================================================================
# DB LOADER & `runprg.py` ENTRYPOINT (`analyze_symbol`)
# ==============================================================================
def _resolve_ohlcv_table(cn, daily: bool = True) -> Tuple[Optional[str], Optional[str]]:
    """Auto-detects the daily or hourly OHLCV table and its date/time column in rcstock."""
    cur = cn.cursor()
    try:
        preferred = (
            ("price_daily", "daily_bar", "ohlcv_daily", "ohlcv_1d", "daily_prices", "equity_daily", "stock_daily")
            if daily
            else ("price_hourly", "hourly_bar", "price_60m", "ohlcv_60m", "ohlcv_1h", "intraday_60m", "intraday_bar")
        )
        cur.execute(
            """
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = DATABASE()
              AND table_type = 'BASE TABLE'
            """
        )
        all_tables = {row[0].lower(): row[0] for row in cur.fetchall()}

        chosen_tbl = next((all_tables[p] for p in preferred if p in all_tables), None)
        if not chosen_tbl:
            # Fallback: find any table having security_id, open, high, low, close
            cur.execute(
                """
                SELECT table_name
                FROM information_schema.columns
                WHERE table_schema = DATABASE()
                  AND LOWER(column_name) IN ('security_id', 'open', 'high', 'low', 'close')
                GROUP BY table_name
                HAVING COUNT(DISTINCT LOWER(column_name)) = 5
                """
            )
            candidates = [r[0] for r in cur.fetchall()]
            for c in candidates:
                cl = c.lower()
                if daily and any(k in cl for k in ("day", "daily", "1d", "eod")):
                    chosen_tbl = c
                    break
                if not daily and any(k in cl for k in ("hour", "60m", "1h", "intra")):
                    chosen_tbl = c
                    break
            if not chosen_tbl and daily and candidates:
                chosen_tbl = candidates[0]

        if not chosen_tbl:
            return None, None

        cur.execute(
            """
            SELECT column_name
            FROM information_schema.columns
            WHERE table_schema = DATABASE() AND table_name = %s
            """,
            (chosen_tbl,),
        )
        cols = {r[0].lower(): r[0] for r in cur.fetchall()}
        date_candidates = (
            ("trade_date", "bar_date", "dt", "date", "pricedate")
            if daily
            else ("bar_time", "bar_dt", "trade_time", "datetime", "dt", "date")
        )
        chosen_col = next((cols[d] for d in date_candidates if d in cols), None)
        return chosen_tbl, chosen_col
    finally:
        cur.close()


def _fetch_db_ohlcv(cn, symbol: str, as_of_date: Optional[str] = None, limit_bars: int = 240) -> pd.DataFrame:
    """Fetches daily OHLCV from MySQL rcstock."""
    sym = symbol.strip().upper()
    tbl, dcol = _resolve_ohlcv_table(cn, daily=True)
    if not tbl or not dcol:
        raise RuntimeError("Could not locate daily OHLCV table in rcstock database.")

    cur = cn.cursor(dictionary=True)
    try:
        cur.execute("SELECT security_id FROM security WHERE UPPER(symbol) = %s LIMIT 1", (sym,))
        sec = cur.fetchone()
        if not sec:
            return pd.DataFrame()
        sec_id = sec["security_id"]

        if as_of_date:
            sql = f"""
                SELECT {dcol} AS date, open, high, low, close, volume
                FROM {tbl}
                WHERE security_id = %s AND {dcol} <= %s
                ORDER BY {dcol} DESC
                LIMIT %s
            """
            cur.execute(sql, (sec_id, as_of_date, limit_bars))
        else:
            sql = f"""
                SELECT {dcol} AS date, open, high, low, close, volume
                FROM {tbl}
                WHERE security_id = %s
                ORDER BY {dcol} DESC
                LIMIT %s
            """
            cur.execute(sql, (sec_id, limit_bars))

        rows = cur.fetchall()
        if not rows:
            return pd.DataFrame()
        return pd.DataFrame(rows).sort_values("date").reset_index(drop=True)
    finally:
        cur.close()


def _fetch_db_4h_ohlcv(cn, symbol: str, as_of_date: Optional[str] = None) -> pd.DataFrame:
    """Fetches hourly bars from rcstock (if available) and resamples to 4H."""
    sym = symbol.strip().upper()
    tbl, dcol = _resolve_ohlcv_table(cn, daily=False)
    if not tbl or not dcol:
        return pd.DataFrame()

    cur = cn.cursor(dictionary=True)
    try:
        cur.execute("SELECT security_id FROM security WHERE UPPER(symbol) = %s LIMIT 1", (sym,))
        sec = cur.fetchone()
        if not sec:
            return pd.DataFrame()
        sec_id = sec["security_id"]

        if as_of_date:
            sql = f"""
                SELECT {dcol} AS date, open, high, low, close, volume
                FROM {tbl}
                WHERE security_id = %s AND DATE({dcol}) <= %s
                ORDER BY {dcol} DESC
                LIMIT 900
            """
            cur.execute(sql, (sec_id, as_of_date))
        else:
            sql = f"""
                SELECT {dcol} AS date, open, high, low, close, volume
                FROM {tbl}
                WHERE security_id = %s
                ORDER BY {dcol} DESC
                LIMIT 900
            """
            cur.execute(sql, (sec_id,))

        rows = cur.fetchall()
        if not rows:
            return pd.DataFrame()
        df_1h = pd.DataFrame(rows).sort_values("date").reset_index(drop=True)
        return resample_1h_to_4h(df_1h)
    finally:
        cur.close()


def analyze_symbol(
    cn,
    symbol: str,
    as_of_date: Optional[str] = None,
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
    period: Optional[str] = None,
    include_partial: bool = False,
) -> List[Dict[str, Any]]:
    """
    Standard `runprg.py` & EOD batch analyzer entrypoint.
    Evaluates a symbol from MySQL `rcstock` across Daily (1D) and 4H (if hourly table exists),
    applying per-symbol rules/resistance/comments from `d100sma_trading.json`.
    """
    global_cfg, sym_map = load_symbol_overrides(CONFIG_FILE)
    sym = symbol.strip().upper()
    stock_cfg = sym_map.get(sym, {"symbol": sym, "exchange": "NSE", "paper_trade": True})

    eval_date = to_date or as_of_date
    sma_period = int(global_cfg.get("sma_period", 100))
    rsi_period = int(global_cfg.get("rsi_period", 14))

    raw_1d = _fetch_db_ohlcv(cn, sym, as_of_date=eval_date, limit_bars=240)
    if raw_1d.empty or len(raw_1d) < sma_period + 5:
        return []

    df_1d = enrich_ohlcv_indicators(raw_1d, sma_period=sma_period, rsi_period=rsi_period)
    close_price = float(df_1d.iloc[-1]["close"])
    bar_date = str(df_1d.iloc[-1]["date"])[:10]

    res_1d = evaluate_timeframe_df("1D", df_1d, stock_cfg, global_cfg) if period in (None, "D", "1D") else {}

    raw_4h = _fetch_db_4h_ohlcv(cn, sym, as_of_date=eval_date) if period in (None, "4H") else pd.DataFrame()
    df_4h = enrich_ohlcv_indicators(raw_4h, sma_period=sma_period, rsi_period=rsi_period) if not raw_4h.empty else None
    res_4h = evaluate_timeframe_df("4H", df_4h, stock_cfg, global_cfg) if df_4h is not None else {}

    raw_signals = (res_1d.get("signals", []) if res_1d else []) + (res_4h.get("signals", []) if res_4h else [])
    clean_signals = apply_mtf_quality_filter(sym, close_price, res_1d, res_4h, raw_signals, stock_cfg=stock_cfg)

    sl_pct = float(global_cfg.get("d100_sl_pct", 2.5)) / 100.0
    tgt_pct = float(global_cfg.get("d100_target_pct", 6.0)) / 100.0

    d1_sma = res_1d.get("sma100", 0.0)
    h4_sma = res_4h.get("sma100", 0.0)
    rsi14 = res_1d.get("rsi14", res_4h.get("rsi14", 0.0))
    vol_ratio = res_1d.get("vol_ratio", res_4h.get("vol_ratio", 0.0))
    res_4m = res_1d.get("res_4m", 0.0)
    sup_4m = res_1d.get("sup_4m", 0.0)
    comment = str(stock_cfg.get("comment", "")).strip()

    if not clean_signals:
        return [{
            "Symbol": sym,
            "Timeframe": period or "1D+4H",
            "Bar_Date": bar_date,
            "Trigger_Date": "",
            "Triggered_Count": 0,
            "Pattern": "None",
            "Bias": "NEUTRAL",
            "Actionable": "NO" if stock_cfg.get("paper_trade", True) else "WATCH_ONLY",
            "Close": round(close_price, 2),
            "Neckline_Trigger": res_4m,
            "Target": None,
            "Stop_Loss": None,
            "Vol_Ratio": vol_ratio,
            "RSI14": rsi14,
            "SMA50": None,
            "SMA100_1D": d1_sma,
            "SMA100_4H": h4_sma,
            "Sup_4M": sup_4m,
            "Res_4M": res_4m,
            "Summary": comment or "No triggered setup",
        }]

    rows: List[Dict[str, Any]] = []
    can_buy = bool(stock_cfg.get("paper_trade", True)) and not bool(stock_cfg.get("alert_only_resistance", False))
    for sig in clean_signals:
        side = sig["direction"]
        if side == "LONG":
            sl = round(close_price * (1.0 - sl_pct), 2)
            tgt = round(close_price * (1.0 + tgt_pct), 2)
        else:
            sl = round(close_price * (1.0 + sl_pct), 2)
            tgt = round(close_price * (1.0 - tgt_pct), 2)

        is_actionable = "YES" if can_buy else "ALERT_ONLY"
        rows.append({
            "Symbol": sym,
            "Timeframe": sig["tf"],
            "Bar_Date": bar_date,
            "Trigger_Date": bar_date,
            "Triggered_Count": len(clean_signals),
            "Pattern": sig["code"],
            "Bias": side,
            "Actionable": is_actionable,
            "Close": round(close_price, 2),
            "Neckline_Trigger": sig.get("trigger_level", res_4m),
            "Target": tgt,
            "Stop_Loss": sl,
            "Vol_Ratio": vol_ratio,
            "RSI14": rsi14,
            "SMA50": None,
            "SMA100_1D": d1_sma,
            "SMA100_4H": h4_sma,
            "Sup_4M": sup_4m,
            "Res_4M": res_4m,
            "Summary": f"{sig['title']} | {comment}".strip(" |"),
        })
    return rows


# ==============================================================================
# LIVE / EOD BOT CLASS
# ==============================================================================
class Daily4H100SMABot:
    def __init__(self, config_path: str = CONFIG_FILE, ledger_path: str = LEDGER_FILE):
        self.local_cfg = load_env(LOCAL_ENV)
        self.market_cfg = {**load_env(MARKET_ENV), **load_env(LIBS_ENV)}

        self.base_dir = self._get_local_cfg("BASE_DIR", BASE_DIR)
        self.data_dir = self._get_local_cfg("DATA_DIR", DATA_DIR)
        self.broker_session_path = _resolve_broker_session_path()

        self.config_path = config_path
        self.ledger_path = ledger_path
        self.cfg = self._load_config()
        self.ledger = self._load_ledger()

        self.ntfy_topic = (
            self._get_local_cfg("NTFY_TOPIC_D100")
            or self._get_local_cfg("NTFY_TOPIC_DAILY")
            or self._get_local_cfg("NTFY_TOPIC_H100")
            or self._get_cfg("NTFY_TOPIC")
        )
        self.tg_token = self._get_local_cfg("TELEGRAM_BOT_TOKEN") or self._get_cfg("TELEGRAM_BOT_TOKEN")
        self.tg_chat_id = self._get_local_cfg("TELEGRAM_CHAT_ID") or self._get_cfg("TELEGRAM_CHAT_ID")

        self.session_meta = load_zerodha_session(self.broker_session_path, BROKER_SESSION_KEY)
        self.api_key = (
            str(self.session_meta.get("api_key", "")).strip()
            or self._get_first_cfg(["ZERODHA_RAX_API_KEY", "KITE_API_KEY", "ZERODHA_API_KEY", "API_KEY"])
        )
        self.access_token = (
            str(self.session_meta.get("token", "")).strip()
            or self._get_first_cfg(["ZERODHA_RAX_ACCESS_TOKEN", "KITE_ACCESS_TOKEN", "ZERODHA_ACCESS_TOKEN"])
        )
        self.kite = self._init_kite()

        self.instrument_tokens: Dict[str, int] = {}
        self.resolved_symbols: Dict[str, str] = {}
        self._tokens_loaded_date: str = ""
        self.alert_cooldown: Dict[str, str] = {}

    def _get_local_cfg(self, key: str, default: str = "") -> str:
        val = self.local_cfg.get(key)
        if val is not None and str(val).strip() != "":
            return str(val).strip()
        return default

    def _get_cfg(self, key: str, default: str = "") -> str:
        val = self.market_cfg.get(key)
        if val is not None and str(val).strip() != "":
            return str(val).strip()
        val_local = self.local_cfg.get(key)
        if val_local is not None and str(val_local).strip() != "":
            return str(val_local).strip()
        return os.getenv(key, default).strip()

    def _get_first_cfg(self, keys: List[str], default: str = "") -> str:
        for k in keys:
            val = self._get_cfg(k)
            if val:
                return val
        return default

    def _load_config(self) -> Dict[str, Any]:
        if not os.path.exists(self.config_path):
            raise FileNotFoundError(f"Watchlist JSON not found: {self.config_path}")
        with open(self.config_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def _load_ledger(self) -> Dict[str, Any]:
        if os.path.exists(self.ledger_path):
            with open(self.ledger_path, "r", encoding="utf-8") as f:
                return json.load(f)
        default_ledger = {
            "initial_capital": float(self.cfg.get("capital_inr", 500000)),
            "realized_pnl": 0.0,
            "open_positions": [],
            "closed_trades": [],
        }
        self._save_ledger(default_ledger)
        return default_ledger

    def _save_ledger(self, data: Optional[Dict[str, Any]] = None) -> None:
        if data is not None:
            self.ledger = data
        with open(self.ledger_path, "w", encoding="utf-8") as f:
            json.dump(self.ledger, f, indent=2, default=str)

    def _init_kite(self) -> KiteConnect:
        kite = KiteConnect(api_key=self.api_key or "missing")
        if self.access_token:
            kite.set_access_token(self.access_token)
        return kite

    def _refresh_kite_token(self) -> None:
        self.broker_session_path = _resolve_broker_session_path()
        meta = load_zerodha_session(self.broker_session_path, BROKER_SESSION_KEY)
        latest_token = str(meta.get("token", "")).strip()
        if latest_token and latest_token != self.access_token:
            self.session_meta = meta
            self.access_token = latest_token
            self.kite.set_access_token(self.access_token)
            logger.info(
                f"Reloaded Zerodha token from {self.broker_session_path} "
                f"[{BROKER_SESSION_KEY} | {meta.get('client_code', '?')} | expires {meta.get('expires', '?')}]"
            )

    def resolve_instrument_tokens(self, force_refresh: bool = False) -> None:
        stocks = self.cfg.get("stocks", [])
        today = now_ist().date()
        today_str = today.strftime("%Y-%m-%d")

        if not force_refresh and self._tokens_loaded_date == today_str and self.instrument_tokens:
            for s in stocks:
                exch = s.get("exchange", "NSE").upper()
                base_sym = s["symbol"].strip().upper()
                cache_key = f"{exch}:{base_sym}"
                if cache_key in self.resolved_symbols:
                    s["resolved_symbol"] = self.resolved_symbols[cache_key]
            return

        exchanges = {s.get("exchange", "NSE").upper() for s in stocks}
        exact_lookup: Dict[str, int] = {}
        mcx_futs: Dict[str, List[Dict[str, Any]]] = {}

        for exch in exchanges:
            logger.info(f"Loading Kite instrument master for {exch}...")
            inst_list = self.kite.instruments(exch)
            for item in inst_list:
                tsym = item["tradingsymbol"]
                exact_lookup[f"{exch}:{tsym}"] = int(item["instrument_token"])
                if exch == "MCX" and item.get("instrument_type") == "FUT":
                    exp = item.get("expiry")
                    if exp and exp >= today:
                        mcx_futs.setdefault(item["name"].upper(), []).append(item)

        self.instrument_tokens.clear()
        self.resolved_symbols.clear()

        for s in stocks:
            exch = s.get("exchange", "NSE").upper()
            base_sym = s["symbol"].strip().upper()
            cache_key = f"{exch}:{base_sym}"

            if s.get("auto_near_future"):
                contracts = sorted(mcx_futs.get(base_sym, []), key=lambda x: x["expiry"])
                if contracts:
                    near = contracts[0]
                    resolved_sym = near["tradingsymbol"]
                    s["resolved_symbol"] = resolved_sym
                    self.resolved_symbols[cache_key] = resolved_sym
                    self.instrument_tokens[f"{exch}:{resolved_sym}"] = int(near["instrument_token"])
                    logger.info(f"Resolved {base_sym} -> {exch}:{resolved_sym} (Expiry: {near['expiry']})")
                else:
                    logger.warning(f"No active MCX future found for {base_sym}")
            else:
                s["resolved_symbol"] = base_sym
                self.resolved_symbols[cache_key] = base_sym
                if cache_key in exact_lookup:
                    self.instrument_tokens[cache_key] = exact_lookup[cache_key]
                else:
                    logger.warning(f"Instrument token not found for {cache_key}")

        self._tokens_loaded_date = today_str

    def run_startup_diagnostics(self) -> bool:
        results: List[Tuple[str, str, str, bool]] = []

        def report(ok: bool, name: str, detail: str = "", critical: bool = True, warn: bool = False) -> bool:
            status = "PASS" if ok else ("WARN" if (warn or not critical) else "FAIL")
            results.append((status, name, detail, critical))
            print(f" [{status}] {name:<26} {detail}")
            return ok

        print("\n" + "=" * 78)
        print(" STARTUP DIAGNOSTICS  (Daily + 4H 100-SMA Paper Trading & EOD Bot)")
        print("=" * 78)

        ist_now = now_ist()
        report(True, "Machine", f"{platform.node()} | Python {platform.python_version()}")
        report(os.path.exists(LOCAL_ENV), "LOCAL_ENV", LOCAL_ENV, critical=False)
        report(os.path.isdir(self.base_dir), "BASE_DIR", self.base_dir, critical=False)
        report(os.path.isdir(self.data_dir), "DATA_DIR", self.data_dir, critical=False)
        report(os.path.exists(LIBS_ENV), "LIBS_ENV", LIBS_ENV, critical=False)
        report(os.path.exists(self.broker_session_path), "BROKER_SESSION", self.broker_session_path)
        report(
            os.path.exists(self.config_path),
            "Watchlist JSON",
            f"{self.config_path} ({len(self.cfg.get('stocks', []))} symbols)",
        )
        report(True, "Ledger File", self.ledger_path, critical=False)
        report(True, "Log File", LOG_FILE, critical=False)
        report(bool(self.ntfy_topic), "Notification Queue", self.ntfy_topic or "NOT SET in .env", critical=False)
        report(bool(self.api_key), "ZERODHA_RAX_API_KEY", _mask_secret(self.api_key))

        sess_info = ""
        if self.session_meta:
            sess_info = (
                f" | {BROKER_SESSION_KEY} ({self.session_meta.get('client_code', '?')} - "
                f"{self.session_meta.get('client_name', '?')}, exp={self.session_meta.get('expires', '?')})"
            )
        report(bool(self.access_token), "KITE_ACCESS_TOKEN", _mask_secret(self.access_token) + sess_info)

        creds_ok = bool(self.api_key and self.access_token)
        net_ok = False
        try:
            socket.gethostbyname("api.kite.trade")
            r = requests.get("https://api.kite.trade", timeout=8)
            net_ok = True
            report(True, "Network -> api.kite.trade", f"reachable (HTTP {r.status_code})")
        except Exception as e:
            report(False, "Network -> api.kite.trade", f"{type(e).__name__}: {e}")

        if creds_ok and net_ok:
            try:
                profile = self.kite.profile()
                report(True, "Kite login (profile)", f"{profile.get('user_name', '?')} ({profile.get('user_id', '?')})")
                self.resolve_instrument_tokens(force_refresh=True)
                report(
                    len(self.instrument_tokens) > 0,
                    "Instrument Tokens",
                    f"Resolved {len(self.instrument_tokens)}/{len(self.cfg.get('stocks', []))} symbols",
                )
            except Exception as e:
                report(False, "Kite login / tokens", f"{type(e).__name__}: {e}")
        else:
            report(False, "Kite login (profile)", "skipped")

        crit_fail = [r for r in results if r[0] == "FAIL"]
        print("=" * 78)
        print(" RESULT: READY" if not crit_fail else f" RESULT: NOT READY ({len(crit_fail)} failures)")
        print("=" * 78 + "\n")
        return not crit_fail

    def _ntfy_post(self, title: str, message: str, priority: str, tags: str) -> Tuple[bool, str]:
        safe_title = title.replace("₹", "Rs ").encode("ascii", "ignore").decode().strip() or "D100SMA Alert"
        try:
            r = requests.post(
                f"https://ntfy.sh/{self.ntfy_topic}",
                data=message.encode("utf-8"),
                headers={"Title": safe_title, "Priority": priority, "Tags": tags},
                timeout=10,
            )
            return r.ok, f"HTTP {r.status_code}"
        except Exception as e:
            return False, f"{type(e).__name__}: {e}"

    def send_alert(
        self,
        alert_key: str,
        candle_stamp: str,
        title: str,
        message: str,
        priority: str = "default",
        tags: str = "chart_with_upwards_trend",
    ) -> None:
        if self.alert_cooldown.get(alert_key) == candle_stamp:
            return
        self.alert_cooldown[alert_key] = candle_stamp
        logger.info(f"[ALERT] {title} | {message.replace(chr(10), ' ; ')}")

        if self.ntfy_topic:
            ok, detail = self._ntfy_post(title, message, priority, tags)
            if not ok:
                logger.error(f"ntfy push failed: {detail}")

        if self.tg_token and self.tg_chat_id:
            try:
                requests.post(
                    f"https://api.telegram.org/bot{self.tg_token}/sendMessage",
                    json={"chat_id": self.tg_chat_id, "text": f"*{title}*\n{message}", "parse_mode": "Markdown"},
                    timeout=10,
                )
            except Exception as e:
                logger.error(f"Telegram push failed: {e}")

    def send_startup_alert(self, mode_label: str = "LOOP") -> None:
        now_dt = now_ist()
        stocks = self.cfg.get("stocks", [])
        open_cnt = len(self.ledger.get("open_positions", []))
        rpnl = float(self.ledger.get("realized_pnl", 0.0))
        interval_min = max(1, int(self.cfg.get("check_interval_minutes", 15)))

        title = f"D100SMA (1D + 4H) Bot RUNNING ({mode_label})"
        message = (
            f"Host: {platform.node()} | Time: {now_dt.strftime('%Y-%m-%d %H:%M:%S IST')}\n"
            f"Queue: {self.ntfy_topic or 'NONE'} | Interval: {interval_min}m\n"
            f"Watchlist: {len(stocks)} symbols | Open Trades: {open_cnt} | Realized P&L: ₹{rpnl:+,.2f}"
        )
        logger.info(f"[STARTUP ALERT] {title} | {message.replace(chr(10), ' ; ')}")
        if self.ntfy_topic:
            self._ntfy_post(title, message, priority="high", tags="rocket")

    def fetch_daily_indicators(self, token: Optional[int]) -> Optional[pd.DataFrame]:
        if not token:
            return None
        sma_period = int(self.cfg.get("sma_period", 100))
        rsi_period = int(self.cfg.get("rsi_period", 14))
        to_dt = now_ist()
        from_dt = to_dt - timedelta(days=260)
        candles = self.kite.historical_data(
            instrument_token=token,
            from_date=from_dt.strftime("%Y-%m-%d %H:%M:%S"),
            to_date=to_dt.strftime("%Y-%m-%d %H:%M:%S"),
            interval="day",
        )
        if not candles or len(candles) < sma_period + 5:
            return None
        return enrich_ohlcv_indicators(pd.DataFrame(candles), sma_period=sma_period, rsi_period=rsi_period)

    def fetch_4h_indicators(self, token: Optional[int]) -> Optional[pd.DataFrame]:
        if not token:
            return None
        sma_period = int(self.cfg.get("sma_period", 100))
        rsi_period = int(self.cfg.get("rsi_period", 14))
        to_dt = now_ist()
        chunks: List[Dict[str, Any]] = []
        cursor_end = to_dt
        for _ in range(3):
            cursor_start = cursor_end - timedelta(days=55)
            part = self.kite.historical_data(
                instrument_token=token,
                from_date=cursor_start.strftime("%Y-%m-%d %H:%M:%S"),
                to_date=cursor_end.strftime("%Y-%m-%d %H:%M:%S"),
                interval="60minute",
            )
            if part:
                chunks.extend(part)
            cursor_end = cursor_start - timedelta(seconds=1)
        if not chunks:
            return None
        df_4h = resample_1h_to_4h(pd.DataFrame(chunks))
        if len(df_4h) < sma_period + 5:
            return None
        return enrich_ohlcv_indicators(df_4h, sma_period=sma_period, rsi_period=rsi_period)

    def analyze_symbol_live(self, stock_cfg: Dict[str, Any], ltp: float) -> Dict[str, Any]:
        exch = stock_cfg.get("exchange", "NSE").upper()
        sym = stock_cfg.get("resolved_symbol", stock_cfg["symbol"]).strip().upper()
        token = self.instrument_tokens.get(f"{exch}:{sym}")

        df_1d = self.fetch_daily_indicators(token)
        df_4h = self.fetch_4h_indicators(token)
        if df_1d is None and df_4h is None:
            return {}

        res_1d = evaluate_timeframe_df("1D", df_1d, stock_cfg, self.cfg, ltp_override=ltp) if df_1d is not None else {}
        res_4h = evaluate_timeframe_df("4H", df_4h, stock_cfg, self.cfg, ltp_override=ltp) if df_4h is not None else {}

        raw_signals = (res_1d.get("signals", []) if res_1d else []) + (res_4h.get("signals", []) if res_4h else [])
        clean_signals = apply_mtf_quality_filter(sym, float(ltp), res_1d, res_4h, raw_signals, stock_cfg=stock_cfg)

        for sig in clean_signals:
            bar_stamp = (res_1d if sig["tf"] == "1D" else res_4h).get("bar_date", now_ist().strftime("%Y-%m-%d"))
            self.send_alert(
                alert_key=f"{sym}:{sig['tf']}:{sig['code']}",
                candle_stamp=bar_stamp,
                title=sig["title"],
                message=sig["detail"],
                priority="high",
                tags="rotating_light" if sig["direction"] == "SHORT" else "chart_with_upwards_trend",
            )

        return {
            "symbol": sym,
            "exchange": exch,
            "paper_trade": stock_cfg.get("paper_trade", True),
            "alert_only_resistance": stock_cfg.get("alert_only_resistance", False),
            "avoid": stock_cfg.get("avoid", False),
            "comment": stock_cfg.get("comment", ""),
            "ltp": float(ltp),
            "d1": res_1d,
            "h4": res_4h,
            "signals": clean_signals,
        }

    # ------------------------------------------------ EOD Actionable Mode
    def run_eod_scan(
        self,
        as_of_date: Optional[str] = None,
        universe_symbols: Optional[List[str]] = None,
        only_triggered: bool = False,
        push_summary: bool = True,
    ) -> pd.DataFrame:
        """
        Runs an End-Of-Day (EOD) actionable scan across MySQL `rcstock` (or watchlist JSON)
        and outputs actionable LONG/SHORT setups, Entry Zone, Stop-Loss, Target, and Chart Notes.
        """
        cn = get_rcstock_db_conn()
        all_rows: List[Dict[str, Any]] = []
        try:
            if universe_symbols:
                symbols = [s.strip().upper() for s in universe_symbols if s.strip()]
            else:
                symbols = [
                    s["symbol"].strip().upper()
                    for s in self.cfg.get("stocks", [])
                    if s.get("exchange", "NSE").upper() == "NSE" and " " not in s["symbol"].strip()
                ]

            scan_lbl = as_of_date or now_ist().strftime("%Y-%m-%d")
            print(f"\n=== D100-SMA EOD ACTIONABLE SCAN [{scan_lbl}] ({len(symbols)} symbols) ===")

            for sym in symbols:
                try:
                    rows = analyze_symbol(cn, sym, as_of_date=as_of_date)
                    all_rows.extend(rows)
                except Exception as e:
                    logger.warning(f"EOD scan skipped {sym}: {e}")
        finally:
            cn.close()

        if not all_rows:
            print("No EOD records generated.")
            return pd.DataFrame()

        df = pd.DataFrame(all_rows)
        if only_triggered:
            df = df[df["Triggered_Count"] > 0].copy()

        df = df.sort_values(by=["Triggered_Count", "Actionable", "Symbol", "Timeframe"], ascending=[False, False, True, True])

        out_dir = os.path.join(self.data_dir, "output", "batch") if os.path.isdir(self.data_dir) else SCRIPT_DIR
        os.makedirs(out_dir, exist_ok=True)
        stamp = as_of_date or now_ist().strftime("%Y-%m-%d")
        out_csv = os.path.join(out_dir, f"d100sma_eod_{stamp}.csv")
        df.to_csv(out_csv, index=False)

        actionable_df = df[df["Triggered_Count"] > 0]
        print(f"\n[ACTIONABLE EOD SETUPS] ({len(actionable_df)} hits)")
        if not actionable_df.empty:
            cols = [
                "Symbol", "Timeframe", "Bar_Date", "Pattern", "Bias", "Actionable",
                "Close", "Neckline_Trigger", "Stop_Loss", "Target", "RSI14", "SMA100_1D", "Summary"
            ]
            show_cols = [c for c in cols if c in actionable_df.columns]
            print(actionable_df[show_cols].to_string(index=False))
        else:
            print("  (none)")

        print(f"\nEOD CSV saved to: {out_csv}")

        if push_summary and not actionable_df.empty and self.ntfy_topic:
            lines = [
                f"{r['Symbol']} [{r['Timeframe']}] {r['Bias']} ({r['Pattern']}) @ ₹{r['Close']} | SL ₹{r['Stop_Loss']} | Tgt ₹{r['Target']}"
                for _, r in actionable_df.head(10).iterrows()
            ]
            self.send_alert(
                alert_key=f"EOD_SUMMARY:{stamp}",
                candle_stamp=stamp,
                title=f"D100 EOD Actionable Setups ({stamp}): {len(actionable_df)} hits",
                message="\n".join(lines),
                priority="high",
                tags="bar_chart",
            )

        return df

    # ------------------------------------------------ Paper Trade Execution
    def manage_paper_positions(self, ltp_map: Dict[str, float]) -> None:
        open_pos = self.ledger.get("open_positions", [])
        if not open_pos:
            return

        still_open = []
        now_str = now_ist().strftime("%Y-%m-%d %H:%M:%S")

        for pos in open_pos:
            sym = pos["symbol"]
            ltp = ltp_map.get(sym)
            if ltp is None:
                still_open.append(pos)
                continue

            side = pos["side"]
            qty = int(pos["qty"])
            entry = float(pos["entry_price"])
            sl = float(pos["sl"])
            target = float(pos["target"])

            exit_reason = None
            if side == "LONG":
                if ltp <= sl:
                    exit_reason = "SL_HIT"
                elif ltp >= target:
                    exit_reason = "TARGET_HIT"
            else:
                if ltp >= sl:
                    exit_reason = "SL_HIT"
                elif ltp <= target:
                    exit_reason = "TARGET_HIT"

            if exit_reason:
                pnl = round((ltp - entry) * qty if side == "LONG" else (entry - ltp) * qty, 2)
                self.ledger["realized_pnl"] = round(float(self.ledger["realized_pnl"]) + pnl, 2)
                pos["exit_time"] = now_str
                pos["exit_price"] = ltp
                pos["exit_reason"] = exit_reason
                pos["realized_pnl"] = pnl
                self.ledger["closed_trades"].append(pos)

                self.send_alert(
                    alert_key=f"EXIT:{sym}:{pos['position_id']}",
                    candle_stamp=now_str,
                    title=f"D100 PAPER EXIT ({exit_reason}): {sym}",
                    message=(
                        f"{side} {qty} qty | Entry ₹{entry:.2f} -> Exit ₹{ltp:.2f}\n"
                        f"Trade P&L: ₹{pnl:+,.2f} | Total P&L: ₹{self.ledger['realized_pnl']:+,.2f}"
                    ),
                    priority="high",
                    tags="moneybag" if pnl >= 0 else "warning",
                )
            else:
                still_open.append(pos)

        self.ledger["open_positions"] = still_open
        self._save_ledger()

    def maybe_open_paper_trade(self, analysis: Dict[str, Any]) -> None:
        if not analysis or not analysis.get("paper_trade", True):
            return
        if analysis.get("alert_only_resistance", False) or analysis.get("avoid", False):
            return
        if not analysis.get("signals"):
            return

        sym = analysis["symbol"]
        ltp = float(analysis["ltp"])
        open_pos = self.ledger.get("open_positions", [])

        if len(open_pos) >= int(self.cfg.get("max_open_positions", 5)):
            return
        if any(p["symbol"] == sym for p in open_pos):
            return

        actionable = [s for s in analysis["signals"] if s["direction"] in ("LONG", "SHORT")]
        if not actionable:
            return

        actionable.sort(key=lambda s: 0 if s["tf"] == "1D" else 1)
        sig = actionable[0]
        side = sig["direction"]
        tf_used = sig["tf"]

        alloc = float(self.cfg.get("allocation_per_trade_inr", 100000))
        qty = math.floor(alloc / ltp)
        if qty < 1:
            return

        sl_pct = float(self.cfg.get("d100_sl_pct", self.cfg.get("sl_pct", 2.5))) / 100.0
        tgt_pct = float(self.cfg.get("d100_target_pct", self.cfg.get("target_pct", 6.0))) / 100.0

        if side == "LONG":
            sl = round(ltp * (1.0 - sl_pct), 2)
            target = round(ltp * (1.0 + tgt_pct), 2)
        else:
            sl = round(ltp * (1.0 + sl_pct), 2)
            target = round(ltp * (1.0 - tgt_pct), 2)

        tf_stats = analysis["d1"] if tf_used == "1D" else analysis["h4"]
        pos_id = f"D100_{tf_used}_{sym}_{int(time.time())}"
        position = {
            "position_id": pos_id,
            "symbol": sym,
            "timeframe": tf_used,
            "side": side,
            "trigger_signal": sig["code"],
            "qty": qty,
            "entry_time": now_ist().strftime("%Y-%m-%d %H:%M:%S"),
            "entry_price": ltp,
            "sl": sl,
            "target": target,
            "sma100_at_entry": tf_stats.get("sma100"),
            "rsi14_at_entry": tf_stats.get("rsi14"),
            "comment": analysis.get("comment", ""),
        }
        self.ledger["open_positions"].append(position)
        self._save_ledger()

        note_line = f"\nNote: {analysis['comment']}" if analysis.get("comment") else ""
        self.send_alert(
            alert_key=f"ENTRY:{pos_id}",
            candle_stamp=position["entry_time"],
            title=f"D100 [{tf_used}] PAPER {side}: {sym} ({qty} qty)",
            message=(
                f"Trigger: {sig['code']} @ ₹{ltp:.2f}\n"
                f"SL: ₹{sl:.2f} | Target: ₹{target:.2f} | {tf_used} 100-SMA: ₹{tf_stats.get('sma100')}{note_line}"
            ),
            priority="high",
            tags="white_check_mark",
        )

    def is_nse_open(self) -> bool:
        now = now_ist()
        if now.weekday() >= 5:
            return False
        t = now.time()
        return datetime.strptime("09:15", "%H:%M").time() <= t <= datetime.strptime("15:30", "%H:%M").time()

    def is_mcx_open(self) -> bool:
        now = now_ist()
        if now.weekday() >= 5:
            return False
        t = now.time()
        return datetime.strptime("09:00", "%H:%M").time() <= t <= datetime.strptime("23:30", "%H:%M").time()

    def is_market_open(self) -> bool:
        return self.is_nse_open() or self.is_mcx_open()

    def run_cycle(self) -> None:
        self._refresh_kite_token()
        self.cfg = self._load_config()
        self.resolve_instrument_tokens()
        stocks = self.cfg.get("stocks", [])
        if not stocks:
            logger.warning("No stocks configured in watchlist JSON.")
            return

        active_stocks = [
            s for s in stocks
            if (s.get("exchange", "NSE").upper() == "NSE" and self.is_nse_open())
            or (s.get("exchange", "NSE").upper() == "MCX" and self.is_mcx_open())
        ]
        if not active_stocks:
            return

        instruments = [
            f"{s.get('exchange', 'NSE').upper()}:{s.get('resolved_symbol', s['symbol']).strip().upper()}"
            for s in active_stocks
        ]
        quotes = self.kite.quote(instruments)
        ltp_map = {k.split(":")[1]: float(v["last_price"]) for k, v in quotes.items()}

        self.manage_paper_positions(ltp_map)

        print(f"\n--- D100-SMA (1D + 4H) SCAN [{now_ist().strftime('%Y-%m-%d %H:%M:%S IST')}] ---")
        print(
            f"{'SYMBOL':<15} {'LTP':>9} | {'1D 100SMA':>9} {'1D%':>6} {'4M/MAN S/R (1D)':>19} | "
            f"{'4H 100SMA':>9} {'4H%':>6} {'RSI':>5}"
        )
        print("-" * 96)

        for s in active_stocks:
            sym = s.get("resolved_symbol", s["symbol"]).strip().upper()
            ltp = ltp_map.get(sym)
            if ltp is None:
                continue

            res = self.analyze_symbol_live(s, ltp)
            if not res:
                continue

            d1 = res.get("d1", {})
            h4 = res.get("h4", {})
            d1_sma = f"₹{d1['sma100']:,.1f}" if d1 else "N/A"
            d1_pct = f"{d1['sma_diff_pct']:+.1f}%" if d1 else "-"
            sr_tag = "*" if (d1 and d1.get("has_manual_res")) else ""
            d1_sr = f"{d1['sup_4m']:.0f}/{d1['res_4m']:.0f}{sr_tag}" if d1 else "-"
            h4_sma = f"₹{h4['sma100']:,.1f}" if h4 else "N/A"
            h4_pct = f"{h4['sma_diff_pct']:+.1f}%" if h4 else "-"
            rsi_val = f"{d1['rsi14']:.1f}" if d1 else (f"{h4['rsi14']:.1f}" if h4 else "-")

            print(
                f"{sym:<15} ₹{res['ltp']:>8,.2f} | {d1_sma:>9} {d1_pct:>6} {d1_sr:>19} | "
                f"{h4_sma:>9} {h4_pct:>6} {rsi_val:>5}"
            )
            self.maybe_open_paper_trade(res)

        print("-" * 96)
        logger.info(
            f"Cycle complete | Open Positions: {len(self.ledger.get('open_positions', []))} | "
            f"Realized P&L: ₹{self.ledger.get('realized_pnl', 0.0):+,.2f}"
        )

    def run(self, run_once: bool = False) -> None:
        if not self.instrument_tokens:
            self.resolve_instrument_tokens(force_refresh=True)

        interval_min = max(1, int(self.cfg.get("check_interval_minutes", 15)))
        self.send_startup_alert(mode_label="ONCE" if run_once else "15M_LOOP")

        if run_once:
            self.run_cycle()
            return

        while True:
            try:
                if self.is_market_open():
                    self.run_cycle()
                else:
                    logger.info(f"Market closed ({now_ist().strftime('%H:%M:%S')} IST). Waiting...")
            except KeyboardInterrupt:
                logger.info("D100SMA bot stopped by user.")
                break
            except Exception as e:
                logger.exception(f"Cycle error: {e}")

            now = now_ist()
            mins_to_next = interval_min - (now.minute % interval_min)
            sleep_sec = max(10, mins_to_next * 60 - now.second + 2)
            logger.info(f"Sleeping {sleep_sec}s until next {interval_min}-minute boundary...")
            time.sleep(sleep_sec)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Daily & 4H 100-SMA Bot & EOD Scanner")
    parser.add_argument("--check", action="store_true", help="Run startup diagnostics only")
    parser.add_argument("--skip-check", action="store_true", help="Skip startup diagnostics")
    parser.add_argument("--once", action="store_true", help="Run a single live Kite scan cycle immediately")
    parser.add_argument("--eod", action="store_true", help="Run EOD actionable scan against MySQL rcstock")
    parser.add_argument("--date", type=str, default=None, help="As-of date YYYY-MM-DD for --eod scan")
    parser.add_argument("--universe", type=str, default=None, help="Universe code for --eod (e.g., NIFTY50, FNO, CUSTOM)")
    parser.add_argument("--only-triggered", action="store_true", help="Show only actionable/triggered rows in --eod")
    args = parser.parse_args()

    bot = Daily4H100SMABot()

    if args.eod:
        uni_syms = None
        if args.universe:
            cn_tmp = get_rcstock_db_conn()
            try:
                if SCRIPT_DIR not in sys.path:
                    sys.path.insert(0, SCRIPT_DIR)
                import runprg
                uni_syms = runprg.resolve_universe(cn_tmp, args.universe)
            finally:
                cn_tmp.close()

        bot.run_eod_scan(
            as_of_date=args.date,
            universe_symbols=uni_syms,
            only_triggered=args.only_triggered,
            push_summary=True,
        )
        sys.exit(0)

    if not args.skip_check:
        ready = bot.run_startup_diagnostics()
        if args.check:
            sys.exit(0 if ready else 1)
        if not ready:
            logger.error("Startup diagnostics failed - bot NOT started.")
            sys.exit(1)
    elif args.check:
        print("--check and --skip-check cannot be combined.")
        sys.exit(2)

    bot.run(run_once=args.once)
