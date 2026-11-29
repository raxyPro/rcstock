import os
import json
import html
import argparse
import logging
from datetime import datetime
import numpy as np
import pandas as pd
import mplfinance as mpf

logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)

# ==============================================================================
# DAILY TECHNICAL ANALYSIS & TRADE SIGNAL CONFIGURATION
# ==============================================================================
CONFIG_FILE = "symbols_config.json"

# Run Mode: "LIVE" or "BACKTEST"
#   - "LIVE"     -> Uses latest available daily bar, writes to output\daily\live
#   - "BACKTEST" -> Cuts off at BACKTEST_LAST_DATE, writes to output\daily\backtest\<BACKTEST_SUBFOLDER>
RUN_MODE = "LIVE"

# Folders & Files
DATA_DIR = os.path.join("data", "daily")
BASE_OUTPUT_DIR = os.path.join("output", "daily")
BACKTEST_SUBFOLDER = "02Nov"             # Used only when RUN_MODE == "BACKTEST"
HTML_FILENAME = "daily_analysis.html"
SIGNALS_JSON_FILENAME = "daily_trade_signals.json"
USE_DELTA_DATA = True                    # True = merge <SYMBOL>_delta.csv with base <SYMBOL>.csv

# Date & Window Parameters
BACKTEST_LAST_DATE = "2026-09-01"        # Ignored in LIVE mode. e.g. "2026-11-11" or None
ANALYSIS_LOOKBACK_DAYS = 252             # ~1 trading year for S&R, 52W high/low, and pattern scan
CHART_CANDLES = 160                      # Daily candles plotted on PNG chart
EXPORT_CSV_ROWS = 300                    # Rows saved to processed <SYMBOL>_daily.csv
TRIGGER_LOOKBACK_DAYS = 2                # Scan last N trading days for actionable triggers

# Indicator Parameters
EMA_FAST = 20
SMA_MID = 50
SMA_SLOW = 200
RSI_PERIOD = 14
VOL_SMA_PERIOD = 20
ATR_PERIOD = 14

# Auto Support/Resistance & Pattern Detection Parameters
SR_WINDOW = 5                            # Swing pivot window (5 trading days on each side)
SR_TOLERANCE_PCT = 0.012                 # 1.20% clustering tolerance for daily S&R zones
SR_MAX_LEVELS = 7                        # Max horizontal S&R lines plotted
PATTERN_TOLERANCE_PCT = 0.015            # 1.50% tolerance for Double Top / Double Bottom peaks/troughs
PATTERN_MIN_SEP_DAYS = 8                 # Minimum trading days between the two peaks/troughs
ATH_RECENT_DAYS = 5                      # Window to flag "ATH touched recently"

# Trade Signal Risk/Reward Parameters
DEFAULT_RR_RATIO = 2.0                   # Default Target 1 Risk:Reward multiple
MIN_RR_RATIO = 1.5                       # Minimum acceptable R:R when capping at next major S&R
ATR_SL_BUFFER_MULT = 0.35                # Buffer below support / above resistance for Stop Loss
# ==============================================================================


def resolve_runtime_settings(mode_override: str | None = None, date_override: str | None = None) -> dict:
    mode = (mode_override or RUN_MODE).strip().upper()
    if mode not in ("LIVE", "BACKTEST"):
        raise ValueError(f"Invalid RUN_MODE '{mode}'. Must be 'LIVE' or 'BACKTEST'.")

    if mode == "LIVE":
        rel_out_dir = os.path.join(BASE_OUTPUT_DIR, "live")
        eff_last_date = None
    else:
        sub = str(BACKTEST_SUBFOLDER).strip()
        rel_out_dir = (
            os.path.join(BASE_OUTPUT_DIR, "backtest", sub)
            if sub
            else os.path.join(BASE_OUTPUT_DIR, "backtest")
        )
        eff_last_date = date_override or BACKTEST_LAST_DATE

    return {
        "mode": mode,
        "data_dir": DATA_DIR,
        "output_dir": rel_out_dir,
        "use_delta_data": USE_DELTA_DATA,
        "backtest_last_date": eff_last_date,
        "analysis_lookback_days": ANALYSIS_LOOKBACK_DAYS,
        "chart_candles": CHART_CANDLES,
        "trigger_lookback_days": TRIGGER_LOOKBACK_DAYS,
        "ema_fast": EMA_FAST,
        "sma_mid": SMA_MID,
        "sma_slow": SMA_SLOW,
        "rsi_period": RSI_PERIOD,
    }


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


def _read_single_daily_csv(csv_path: str) -> pd.DataFrame:
    df = pd.read_csv(csv_path)

    date_col = None
    for candidate in ("Date", "Timestamp_IST", "Datetime"):
        if candidate in df.columns:
            date_col = candidate
            break
    if date_col is None:
        date_col = df.columns[0]

    df[date_col] = pd.to_datetime(df[date_col])
    if df[date_col].dt.tz is not None:
        df[date_col] = df[date_col].dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
    df[date_col] = df[date_col].dt.normalize()

    if date_col != "Date":
        df.rename(columns={date_col: "Date"}, inplace=True)

    df.set_index("Date", inplace=True)
    return df


def load_combined_daily_df(s_name: str, data_dir: str) -> tuple[pd.DataFrame, str, str | None]:
    raw_csv_path = os.path.join(data_dir, f"{s_name}.csv")
    if not os.path.exists(raw_csv_path):
        raise FileNotFoundError(f"Missing base daily file: {raw_csv_path}")

    df_base = _read_single_daily_csv(raw_csv_path)
    used_delta_path = None

    if USE_DELTA_DATA:
        delta_candidates = [
            os.path.join(data_dir, f"{s_name}_delta.csv"),
            os.path.join(data_dir, f"{s_name}_daily_delta.csv"),
        ]
        for candidate_path in delta_candidates:
            if os.path.exists(candidate_path):
                df_delta = _read_single_daily_csv(candidate_path)
                if not df_delta.empty:
                    df_base = pd.concat([df_base, df_delta])
                    used_delta_path = candidate_path
                break

    df_base.sort_index(inplace=True)
    df_base = df_base[~df_base.index.duplicated(keep="last")]
    df_base.dropna(subset=["Open", "High", "Low", "Close"], inplace=True)
    if "Volume" not in df_base.columns:
        df_base["Volume"] = 0.0
    else:
        df_base["Volume"] = df_base["Volume"].fillna(0.0)

    return df_base, raw_csv_path, used_delta_path


# ==============================================================================
# TECHNICAL INDICATORS
# ==============================================================================
def compute_rsi(series: pd.Series, period: int = 14) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def compute_atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    high_low = df["High"] - df["Low"]
    high_close = (df["High"] - df["Close"].shift(1)).abs()
    low_close = (df["Low"] - df["Close"].shift(1)).abs()
    tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()


def compute_adx(df: pd.DataFrame, period: int = 14) -> pd.Series:
    up_move = df["High"].diff()
    down_move = -df["Low"].diff()
    plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0.0)
    minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0.0)

    atr = compute_atr(df, period).replace(0, np.nan)
    plus_di = 100 * pd.Series(plus_dm, index=df.index).ewm(alpha=1 / period, min_periods=period, adjust=False).mean() / atr
    minus_di = 100 * pd.Series(minus_dm, index=df.index).ewm(alpha=1 / period, min_periods=period, adjust=False).mean() / atr
    dx = (100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan))
    return dx.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()


def linear_slope(values: np.ndarray) -> float:
    clean = np.asarray(values, dtype=float)
    clean = clean[~np.isnan(clean)]
    n = len(clean)
    if n < 2:
        return 0.0
    x = np.arange(n, dtype=float)
    x_mean = x.mean()
    denom = np.sum((x - x_mean) ** 2)
    if denom == 0:
        return 0.0
    return float(np.sum((x - x_mean) * (clean - clean.mean())) / denom)


# ==============================================================================
# AUTO SUPPORT & RESISTANCE
# ==============================================================================
def detect_support_resistance(
    df: pd.DataFrame,
    window: int = SR_WINDOW,
    tolerance_pct: float = SR_TOLERANCE_PCT,
    max_levels: int = SR_MAX_LEVELS
) -> list[dict]:
    highs = df["High"].values
    lows = df["Low"].values
    n = len(df)
    raw_pivots = []

    for i in range(window, n - window):
        recency_weight = 1.5 if i >= (n - 60) else 1.0
        if highs[i] == np.max(highs[i - window : i + window + 1]):
            raw_pivots.append((float(highs[i]), recency_weight))
        if lows[i] == np.min(lows[i - window : i + window + 1]):
            raw_pivots.append((float(lows[i]), recency_weight))

    raw_pivots.append((float(np.max(highs)), 1.5))
    raw_pivots.append((float(np.min(lows)), 1.5))

    raw_pivots.sort(key=lambda x: x[0])
    clusters = []
    for price, weight in raw_pivots:
        placed = False
        for cluster in clusters:
            mean_price = np.mean([p for p, _ in cluster])
            if abs(price - mean_price) / mean_price <= tolerance_pct:
                cluster.append((price, weight))
                placed = True
                break
        if not placed:
            clusters.append([(price, weight)])

    curr_close = float(df["Close"].iloc[-1])
    levels = []
    for cluster in clusters:
        touches = len(cluster)
        score = sum(w for _, w in cluster)
        if touches >= 2 or score >= 1.5:
            lvl = round(float(np.mean([p for p, _ in cluster])), 2)
            role = "RESISTANCE" if lvl > curr_close else "SUPPORT"
            dist_pct = round(((lvl - curr_close) / curr_close) * 100, 2)
            levels.append({
                "level": lvl,
                "role": role,
                "touches": touches,
                "score": round(score, 1),
                "distance_pct": dist_pct
            })

    levels.sort(key=lambda x: x["score"], reverse=True)
    return sorted(levels[:max_levels], key=lambda x: x["level"], reverse=True)


# ==============================================================================
# DETAILED TECHNICAL DIAGNOSTICS
# ==============================================================================
def analyze_ma_and_50sma_slope(df: pd.DataFrame) -> dict:
    curr = df.iloc[-1]
    close = float(curr["Close"])
    ema20 = float(curr["EMA_20"])
    sma50 = float(curr["SMA_50"])
    sma200 = float(curr["SMA_200"]) if not np.isnan(curr["SMA_200"]) else None

    sma50_series = df["SMA_50"].dropna()
    slope_10d_pts = linear_slope(sma50_series.tail(10).values)
    slope_10d_pct_per_day = (slope_10d_pts / sma50) * 100 if sma50 else 0.0

    prev_5_sma = float(sma50_series.iloc[-6]) if len(sma50_series) >= 6 else float(sma50_series.iloc[0])
    prev_10_sma = float(sma50_series.iloc[-11]) if len(sma50_series) >= 11 else float(sma50_series.iloc[0])
    chg_5d_pct = ((sma50 - prev_5_sma) / prev_5_sma) * 100
    chg_10d_pct = ((sma50 - prev_10_sma) / prev_10_sma) * 100

    prior_slope_pts = linear_slope(sma50_series.iloc[-15:-5].values) if len(sma50_series) >= 15 else slope_10d_pts
    if abs(slope_10d_pts) > abs(prior_slope_pts) * 1.15:
        slope_momentum = "Accelerating"
    elif abs(slope_10d_pts) < abs(prior_slope_pts) * 0.85:
        slope_momentum = "Decelerating / Flattening"
    else:
        slope_momentum = "Steady"

    if slope_10d_pct_per_day >= 0.12:
        slope_label = "STRONGLY RISING"
    elif slope_10d_pct_per_day >= 0.03:
        slope_label = "RISING"
    elif slope_10d_pct_per_day <= -0.12:
        slope_label = "STRONGLY FALLING"
    elif slope_10d_pct_per_day <= -0.03:
        slope_label = "FALLING"
    else:
        slope_label = "FLAT / SIDEWAYS"

    if sma200 is not None:
        if close > ema20 > sma50 > sma200:
            ma_alignment = "Full Bullish Stack (Close > 20 EMA > 50 SMA > 200 SMA)"
        elif close < ema20 < sma50 < sma200:
            ma_alignment = "Full Bearish Stack (Close < 20 EMA < 50 SMA < 200 SMA)"
        elif close > sma200 and close < sma50:
            ma_alignment = "Primary Uptrend Pullback (Above 200 SMA, Below 50 SMA)"
        elif close < sma200 and close > sma50:
            ma_alignment = "Counter-Trend Rally (Above 50 SMA, Below 200 SMA)"
        else:
            ma_alignment = "Mixed / Transitional MA Structure"
    else:
        if close > ema20 > sma50:
            ma_alignment = "Bullish Short/Mid Stack (Close > 20 EMA > 50 SMA)"
        elif close < ema20 < sma50:
            ma_alignment = "Bearish Short/Mid Stack (Close < 20 EMA < 50 SMA)"
        else:
            ma_alignment = "Mixed Short/Mid MA Structure"

    cross_note = "None in last 10 sessions"
    if sma200 is not None and len(df.dropna(subset=["SMA_50", "SMA_200"])) >= 11:
        sub = df.dropna(subset=["SMA_50", "SMA_200"]).tail(11)
        diff_prev = sub["SMA_50"].shift(1) - sub["SMA_200"].shift(1)
        diff_curr = sub["SMA_50"] - sub["SMA_200"]
        golden = sub[(diff_prev <= 0) & (diff_curr > 0)]
        death = sub[(diff_prev >= 0) & (diff_curr < 0)]
        if not golden.empty:
            cross_note = f"Golden Cross (50 SMA crossed above 200 SMA) on {golden.index[-1].strftime('%Y-%m-%d')}"
        elif not death.empty:
            cross_note = f"Death Cross (50 SMA crossed below 200 SMA) on {death.index[-1].strftime('%Y-%m-%d')}"

    dist_ema20_pct = round(((close - ema20) / ema20) * 100, 2)
    dist_sma50_pct = round(((close - sma50) / sma50) * 100, 2)
    dist_sma200_pct = round(((close - sma200) / sma200) * 100, 2) if sma200 else None

    summary = (
        f"{ma_alignment}. 50 SMA is {slope_label} ({slope_momentum}, {chg_5d_pct:+.2f}% over 5D, "
        f"{slope_10d_pct_per_day:+.3f}%/day). Price sits {dist_sma50_pct:+.2f}% from 50 SMA"
        + (f" and {dist_sma200_pct:+.2f}% from 200 SMA." if dist_sma200_pct is not None else ".")
    )

    return {
        "ema_20": round(ema20, 2),
        "sma_50": round(sma50, 2),
        "sma_200": round(sma200, 2) if sma200 is not None else None,
        "dist_ema20_pct": dist_ema20_pct,
        "dist_sma50_pct": dist_sma50_pct,
        "dist_sma200_pct": dist_sma200_pct,
        "ma_alignment": ma_alignment,
        "sma50_slope_label": slope_label,
        "sma50_slope_momentum": slope_momentum,
        "sma50_slope_pts_per_day": round(slope_10d_pts, 3),
        "sma50_slope_pct_per_day": round(slope_10d_pct_per_day, 3),
        "sma50_5d_change_pct": round(chg_5d_pct, 2),
        "sma50_10d_change_pct": round(chg_10d_pct, 2),
        "ma_crossover_event": cross_note,
        "summary": summary
    }


def analyze_rsi_trend(df: pd.DataFrame) -> dict:
    rsi_series = df["RSI_14"].dropna()
    curr_rsi = float(rsi_series.iloc[-1])
    prev_rsi = float(rsi_series.iloc[-2]) if len(rsi_series) >= 2 else curr_rsi
    rsi_5d_ago = float(rsi_series.iloc[-6]) if len(rsi_series) >= 6 else float(rsi_series.iloc[0])

    slope_14d = linear_slope(rsi_series.tail(14).values)
    if slope_14d >= 0.45:
        trend_label = "RISING"
    elif slope_14d <= -0.45:
        trend_label = "FALLING"
    else:
        trend_label = "SIDEWAYS / NEUTRAL"

    if curr_rsi >= 70:
        regime = "Overbought (>= 70)"
    elif curr_rsi >= 55:
        regime = "Bullish Momentum Zone (55–70)"
    elif curr_rsi >= 45:
        regime = "Neutral / Equilibrium Zone (45–55)"
    elif curr_rsi >= 30:
        regime = "Bearish Momentum Zone (30–45)"
    else:
        regime = "Oversold (<= 30)"

    divergence = "No clear RSI divergence"
    if len(df) >= 30:
        first_half = df.iloc[-30:-15]
        second_half = df.iloc[-15:]
        p_high_1, p_high_2 = float(first_half["High"].max()), float(second_half["High"].max())
        r_high_1, r_high_2 = float(first_half["RSI_14"].max()), float(second_half["RSI_14"].max())

        p_low_1, p_low_2 = float(first_half["Low"].min()), float(second_half["Low"].min())
        r_low_1, r_low_2 = float(first_half["RSI_14"].min()), float(second_half["RSI_14"].min())

        if p_high_2 > p_high_1 * 1.005 and r_high_2 < r_high_1 - 3.0:
            divergence = f"Bearish RSI Divergence (Higher price high {round(p_high_2, 2)} vs {round(p_high_1, 2)}, lower RSI peak {round(r_high_2, 1)} vs {round(r_high_1, 1)})"
        elif p_low_2 < p_low_1 * 0.995 and r_low_2 > r_low_1 + 3.0:
            divergence = f"Bullish RSI Divergence (Lower price low {round(p_low_2, 2)} vs {round(p_low_1, 2)}, higher RSI trough {round(r_low_2, 1)} vs {round(r_low_1, 1)})"

    summary = (
        f"RSI(14) at {curr_rsi:.1f} ({regime}), trending {trend_label} "
        f"(14D slope: {slope_14d:+.2f} pts/day; 5D change: {curr_rsi - rsi_5d_ago:+.1f}). {divergence}."
    )

    return {
        "current": round(curr_rsi, 2),
        "prev_day": round(prev_rsi, 2),
        "change_5d": round(curr_rsi - rsi_5d_ago, 2),
        "slope_14d_pts_per_day": round(slope_14d, 3),
        "trend_label": trend_label,
        "regime": regime,
        "divergence": divergence,
        "summary": summary
    }


def analyze_volume_trend(df: pd.DataFrame) -> dict:
    vol_series = df["Volume"]
    if vol_series.sum() <= 0:
        return {
            "available": False,
            "latest_volume": 0,
            "avg_20d_volume": 0,
            "rvol_20d": None,
            "volume_trend_label": "UNAVAILABLE (Index / Zero Volume)",
            "accumulation_distribution": "N/A",
            "up_down_volume_ratio": None,
            "summary": "Volume data is zero/unavailable for this symbol."
        }

    curr_vol = float(vol_series.iloc[-1])
    vol_sma20 = float(df["Vol_SMA_20"].iloc[-1]) if not np.isnan(df["Vol_SMA_20"].iloc[-1]) else float(vol_series.tail(20).mean())
    rvol = curr_vol / vol_sma20 if vol_sma20 > 0 else 1.0

    vol_slope_10d = linear_slope(vol_series.tail(10).values)
    vol_slope_pct = (vol_slope_10d / vol_sma20) * 100 if vol_sma20 > 0 else 0.0

    if vol_slope_pct >= 3.0:
        vol_trend = "EXPANDING"
    elif vol_slope_pct <= -3.0:
        vol_trend = "CONTRACTING"
    else:
        vol_trend = "STEADY"

    recent_20 = df.tail(20)
    up_vol = float(recent_20.loc[recent_20["Close"] >= recent_20["Open"], "Volume"].sum())
    down_vol = float(recent_20.loc[recent_20["Close"] < recent_20["Open"], "Volume"].sum())
    ud_ratio = round(up_vol / down_vol, 2) if down_vol > 0 else 9.99

    if ud_ratio >= 1.35:
        acc_dist = f"Accumulation Bias (Up-day vol {ud_ratio}x Down-day vol over 20D)"
    elif ud_ratio <= 0.75:
        acc_dist = f"Distribution Bias (Up-day vol {ud_ratio}x Down-day vol over 20D)"
    else:
        acc_dist = f"Balanced Volume Flow (Up/Down vol ratio {ud_ratio}x over 20D)"

    price_chg_pct = ((float(df["Close"].iloc[-1]) - float(df["Close"].iloc[-2])) / float(df["Close"].iloc[-2])) * 100
    if rvol >= 2.0:
        spike_note = f"High-Volume Spike ({rvol:.2f}x 20D avg) on {price_chg_pct:+.2f}% daily move"
    elif rvol >= 1.25:
        spike_note = f"Above-Average Participation ({rvol:.2f}x 20D avg)"
    elif rvol <= 0.65:
        spike_note = f"Subdued / Dry Volume ({rvol:.2f}x 20D avg)"
    else:
        spike_note = f"Normal Participation ({rvol:.2f}x 20D avg)"

    summary = (
        f"{spike_note}. 10D volume trend is {vol_trend} ({vol_slope_pct:+.1f}%/day vs 20D avg). {acc_dist}."
    )

    return {
        "available": True,
        "latest_volume": int(curr_vol),
        "avg_20d_volume": int(vol_sma20),
        "rvol_20d": round(rvol, 2),
        "volume_trend_label": vol_trend,
        "volume_slope_pct_per_day": round(vol_slope_pct, 2),
        "up_down_volume_ratio": ud_ratio,
        "accumulation_distribution": acc_dist,
        "participation_note": spike_note,
        "summary": summary
    }


def detect_chart_patterns_and_ath(full_df: pd.DataFrame, lookback_df: pd.DataFrame) -> dict:
    curr = lookback_df.iloc[-1]
    prev = lookback_df.iloc[-2]
    curr_date = lookback_df.index[-1]
    curr_close = float(curr["Close"])
    curr_high = float(curr["High"])
    curr_low = float(curr["Low"])

    ath_price = float(full_df["High"].max())
    ath_date = full_df["High"].idxmax()
    days_since_ath = int((full_df.index.get_loc(curr_date)) - (full_df.index.get_loc(ath_date)))
    pct_from_ath = round(((curr_close - ath_price) / ath_price) * 100, 2)

    if days_since_ath == 0:
        ath_status = f"NEW ALL-TIME HIGH TOUCHED TODAY ({ath_price:.2f})"
    elif days_since_ath <= ATH_RECENT_DAYS:
        ath_status = f"ATH TOUCHED RECENTLY ({days_since_ath} session(s) ago on {ath_date.strftime('%Y-%m-%d')} at {ath_price:.2f}; currently {pct_from_ath:+.2f}%)"
    elif abs(pct_from_ath) <= 2.0:
        ath_status = f"NEAR ALL-TIME HIGH ({pct_from_ath:+.2f}% below ATH {ath_price:.2f} set on {ath_date.strftime('%Y-%m-%d')})"
    else:
        ath_status = f"{pct_from_ath:+.2f}% below ATH {ath_price:.2f} (set {ath_date.strftime('%Y-%m-%d')}, {days_since_ath} sessions ago)"

    high_52w = float(lookback_df["High"].max())
    low_52w = float(lookback_df["Low"].min())
    pct_from_52w_high = round(((curr_close - high_52w) / high_52w) * 100, 2)
    pct_from_52w_low = round(((curr_close - low_52w) / low_52w) * 100, 2)

    scan_df = lookback_df.tail(130)
    highs = scan_df["High"].values
    lows = scan_df["Low"].values
    dates = scan_df.index
    n = len(scan_df)
    w = 4

    swing_highs = [i for i in range(w, n - w) if highs[i] == np.max(highs[i - w : i + w + 1])]
    swing_lows = [i for i in range(w, n - w) if lows[i] == np.min(lows[i - w : i + w + 1])]

    detected_patterns = []
    chart_markers = []

    double_top = None
    for idx_b in range(len(swing_highs) - 1, 0, -1):
        p2 = swing_highs[idx_b]
        if (n - 1 - p2) > 25:
            continue
        for idx_a in range(idx_b - 1, -1, -1):
            p1 = swing_highs[idx_a]
            sep = p2 - p1
            if sep < PATTERN_MIN_SEP_DAYS or sep > 75:
                continue
            h1, h2 = float(highs[p1]), float(highs[p2])
            if abs(h1 - h2) / max(h1, h2) <= PATTERN_TOLERANCE_PCT:
                valley_idx = p1 + int(np.argmin(lows[p1 : p2 + 1]))
                neckline = float(lows[valley_idx])
                peak_avg = (h1 + h2) / 2.0
                if (peak_avg - neckline) / peak_avg >= 0.025 and curr_close <= peak_avg * 1.01:
                    status = (
                        "CONFIRMED (Closed below neckline)"
                        if curr_close < neckline
                        else f"FORMING / UNCONFIRMED (Neckline at {neckline:.2f})"
                    )
                    double_top = {
                        "pattern": "DOUBLE TOP",
                        "status": status,
                        "peak_1": {"date": dates[p1].strftime("%Y-%m-%d"), "price": round(h1, 2)},
                        "peak_2": {"date": dates[p2].strftime("%Y-%m-%d"), "price": round(h2, 2)},
                        "neckline": round(neckline, 2),
                        "separation_days": sep
                    }
                    detected_patterns.append(
                        f"Double Top ({status}): Peaks at {h1:.2f} ({dates[p1].strftime('%d %b')}) & "
                        f"{h2:.2f} ({dates[p2].strftime('%d %b')}), Neckline {neckline:.2f}"
                    )
                    chart_markers.append(("TOP", dates[p1], h1))
                    chart_markers.append(("TOP", dates[p2], h2))
                    break
        if double_top:
            break

    double_bottom = None
    for idx_b in range(len(swing_lows) - 1, 0, -1):
        t2 = swing_lows[idx_b]
        if (n - 1 - t2) > 25:
            continue
        for idx_a in range(idx_b - 1, -1, -1):
            t1 = swing_lows[idx_a]
            sep = t2 - t1
            if sep < PATTERN_MIN_SEP_DAYS or sep > 75:
                continue
            l1, l2 = float(lows[t1]), float(lows[t2])
            if abs(l1 - l2) / min(l1, l2) <= PATTERN_TOLERANCE_PCT:
                ridge_idx = t1 + int(np.argmax(highs[t1 : t2 + 1]))
                neckline = float(highs[ridge_idx])
                trough_avg = (l1 + l2) / 2.0
                if (neckline - trough_avg) / trough_avg >= 0.025 and curr_close >= trough_avg * 0.99:
                    status = (
                        "CONFIRMED (Closed above neckline)"
                        if curr_close > neckline
                        else f"FORMING / UNCONFIRMED (Neckline at {neckline:.2f})"
                    )
                    double_bottom = {
                        "pattern": "DOUBLE BOTTOM",
                        "status": status,
                        "trough_1": {"date": dates[t1].strftime("%Y-%m-%d"), "price": round(l1, 2)},
                        "trough_2": {"date": dates[t2].strftime("%Y-%m-%d"), "price": round(l2, 2)},
                        "neckline": round(neckline, 2),
                        "separation_days": sep
                    }
                    detected_patterns.append(
                        f"Double Bottom ({status}): Troughs at {l1:.2f} ({dates[t1].strftime('%d %b')}) & "
                        f"{l2:.2f} ({dates[t2].strftime('%d %b')}), Neckline {neckline:.2f}"
                    )
                    chart_markers.append(("BOTTOM", dates[t1], l1))
                    chart_markers.append(("BOTTOM", dates[t2], l2))
                    break
        if double_bottom:
            break

    if days_since_ath == 0:
        detected_patterns.insert(0, f"All-Time High Breakout / Touch Today ({ath_price:.2f})")
        chart_markers.append(("ATH", curr_date, curr_high))
    elif days_since_ath <= ATH_RECENT_DAYS:
        detected_patterns.insert(0, f"Recent All-Time High ({ath_price:.2f} on {ath_date.strftime('%d %b')}, {days_since_ath}D ago)")
        if ath_date in scan_df.index:
            chart_markers.append(("ATH", ath_date, ath_price))
    elif curr_high >= high_52w:
        detected_patterns.insert(0, f"52-Week High Touched Today ({high_52w:.2f})")

    bb_mid = lookback_df["Close"].rolling(20).mean()
    bb_std = lookback_df["Close"].rolling(20).std()
    bb_width = ((4 * bb_std) / bb_mid).dropna()
    if len(bb_width) >= 60:
        curr_bbw = float(bb_width.iloc[-1])
        bbw_pct_rank = float((bb_width.tail(120) <= curr_bbw).mean() * 100)
        if bbw_pct_rank <= 15.0:
            detected_patterns.append(
                f"Volatility Squeeze / Tight Range (20D Bollinger Band width at {curr_bbw*100:.1f}%, {bbw_pct_rank:.0f}th percentile)"
            )

    prev_high = float(prev["High"])
    prev_low = float(prev["Low"])
    prev_close = float(prev["Close"])
    curr_open = float(curr["Open"])
    atr_val = float(lookback_df["ATR_14"].iloc[-1])

    if curr_high < prev_high and curr_low > prev_low:
        detected_patterns.append("Inside Day Candle (Consolidation inside prior session's high-low range)")
    elif atr_val > 0 and (curr_high - curr_low) >= 1.8 * atr_val:
        bar_dir = "Bullish" if curr_close >= curr_open else "Bearish"
        detected_patterns.append(f"{bar_dir} Range Expansion Bar ({(curr_high - curr_low)/atr_val:.1f}x ATR(14))")

    gap_pct = ((curr_open - prev_close) / prev_close) * 100
    if abs(gap_pct) >= 1.0:
        gap_type = "Gap Up" if gap_pct > 0 else "Gap Down"
        detected_patterns.append(f"Session {gap_type} ({gap_pct:+.2f}% vs prior close {prev_close:.2f})")

    if not detected_patterns:
        detected_patterns.append("No major classical reversal or breakout pattern detected in the current window.")

    return {
        "ath_price": round(ath_price, 2),
        "ath_date": ath_date.strftime("%Y-%m-%d"),
        "days_since_ath": days_since_ath,
        "pct_from_ath": pct_from_ath,
        "ath_status": ath_status,
        "high_52w": round(high_52w, 2),
        "low_52w": round(low_52w, 2),
        "pct_from_52w_high": pct_from_52w_high,
        "pct_from_52w_low": pct_from_52w_low,
        "double_top": double_top,
        "double_bottom": double_bottom,
        "patterns_list": detected_patterns,
        "chart_markers": chart_markers
    }


def analyze_momentum_and_volatility(df: pd.DataFrame) -> dict:
    curr = df.iloc[-1]
    prev = df.iloc[-2]
    close = float(curr["Close"])
    prev_close = float(prev["Close"])
    day_chg_pct = ((close - prev_close) / prev_close) * 100

    atr = float(curr["ATR_14"])
    atr_pct = (atr / close) * 100 if close > 0 else 0.0

    adx = float(curr["ADX_14"]) if not np.isnan(curr["ADX_14"]) else 0.0
    if adx >= 25:
        adx_regime = f"Strong Trend Regime (ADX {adx:.1f} >= 25)"
    elif adx >= 18:
        adx_regime = f"Developing Trend (ADX {adx:.1f})"
    else:
        adx_regime = f"Weak / Range-Bound Regime (ADX {adx:.1f} < 18)"

    macd_val = float(curr["MACD"])
    macd_sig = float(curr["MACD_Signal"])
    macd_hist = float(curr["MACD_Hist"])
    prev_hist = float(prev["MACD_Hist"])
    hist_dir = "Expanding" if abs(macd_hist) > abs(prev_hist) else "Contracting"
    macd_state = (
        f"{'Bullish' if macd_val > macd_sig else 'Bearish'} "
        f"(MACD {macd_val:.2f} vs Signal {macd_sig:.2f}, Hist {macd_hist:+.2f} {hist_dir})"
    )

    return {
        "day_change_pct": round(day_chg_pct, 2),
        "atr_14": round(atr, 2),
        "atr_14_pct": round(atr_pct, 2),
        "adx_14": round(adx, 2),
        "adx_regime": adx_regime,
        "macd": round(macd_val, 2),
        "macd_signal": round(macd_sig, 2),
        "macd_hist": round(macd_hist, 2),
        "macd_state": macd_state
    }


# ==============================================================================
# DAILY ACTIONABLE TRADE SIGNAL ENGINE
# ==============================================================================
def _compute_targets_and_rr(
    direction: str,
    entry: float,
    sl: float,
    sr_levels: list[dict],
    default_rr: float = DEFAULT_RR_RATIO,
    min_rr: float = MIN_RR_RATIO
) -> tuple[float, float, float] | None:
    """Computes Target 1, Target 2, and effective R:R while respecting major S&R walls."""
    risk = abs(entry - sl)
    if risk <= 0:
        return None

    if direction == "BUY":
        raw_t1 = entry + default_rr * risk
        # Check if a strong resistance wall sits between entry and raw_t1
        blocking_res = sorted(
            [x["level"] for x in sr_levels if x["level"] > entry * 1.004 and x["touches"] >= 2]
        )
        t1 = raw_t1
        if blocking_res and blocking_res[0] < raw_t1:
            rr_to_res = (blocking_res[0] - entry) / risk
            if rr_to_res >= min_rr:
                t1 = blocking_res[0]
            else:
                return None
        t2 = entry + (default_rr + 1.0) * risk
    else:
        raw_t1 = entry - default_rr * risk
        blocking_sup = sorted(
            [x["level"] for x in sr_levels if x["level"] < entry * 0.996 and x["touches"] >= 2],
            reverse=True
        )
        t1 = raw_t1
        if blocking_sup and blocking_sup[0] > raw_t1:
            rr_to_sup = (entry - blocking_sup[0]) / risk
            if rr_to_sup >= min_rr:
                t1 = blocking_sup[0]
            else:
                return None
        t2 = entry - (default_rr + 1.0) * risk

    eff_rr = round(abs(t1 - entry) / risk, 2)
    return round(t1, 2), round(t2, 2), eff_rr


def evaluate_daily_trade_signals(
    symbol: str,
    lookback_df: pd.DataFrame,
    sr_levels: list[dict],
    ma_analysis: dict,
    pattern_analysis: dict,
    trigger_days: int = TRIGGER_LOOKBACK_DAYS
) -> tuple[dict, list[dict]]:
    """
    Scans the last `trigger_days` daily bars for actionable BUY / SELL setups
    and determines the latest overall trade stance (BUY / SELL / WAIT).
    """
    n = len(lookback_df)
    start_idx = max(2, n - trigger_days)
    triggers = []

    sma50_slope = ma_analysis["sma50_slope_label"]
    all_levels = sorted([x["level"] for x in sr_levels])

    for i in range(start_idx, n):
        bar = lookback_df.iloc[i]
        prev = lookback_df.iloc[i - 1]
        bar_date = lookback_df.index[i].strftime("%Y-%m-%d")

        o = float(bar["Open"])
        h = float(bar["High"])
        l = float(bar["Low"])
        c = float(bar["Close"])
        prev_c = float(prev["Close"])
        ema20 = float(bar["EMA_20"])
        sma50 = float(bar["SMA_50"])
        sma200 = float(bar["SMA_200"]) if not np.isnan(bar["SMA_200"]) else None
        rsi = float(bar["RSI_14"])
        atr = float(bar["ATR_14"]) if not np.isnan(bar["ATR_14"]) else c * 0.015

        bullish_candle = c > o and c > prev_c
        bearish_candle = c < o and c < prev_c
        above_200 = (sma200 is None) or (c > sma200)
        below_200 = (sma200 is None) or (c < sma200)

        # ------------------------------------------------------------------
        # 1. BULLISH SETUPS (Requires price > 50 SMA & non-falling 50 SMA)
        # ------------------------------------------------------------------
        if c > sma50 and "FALLING" not in sma50_slope and above_200 and 45 <= rsi <= 73:
            # A) Confirmed Double Bottom Neckline Breakout
            db = pattern_analysis.get("double_bottom")
            if db and i == n - 1 and c > db["neckline"] and prev_c <= db["neckline"] and bullish_candle:
                sl = round(min(l, db["neckline"]) - ATR_SL_BUFFER_MULT * atr, 2)
                targets = _compute_targets_and_rr("BUY", c, sl, sr_levels)
                if targets:
                    triggers.append({
                        "trigger_date": bar_date,
                        "symbol": symbol,
                        "signal": "BUY",
                        "setup": "DOUBLE_BOTTOM_BREAKOUT",
                        "entry": round(c, 2),
                        "sl": sl,
                        "target_1": targets[0],
                        "target_2": targets[1],
                        "rr": targets[2],
                        "rsi": round(rsi, 1),
                        "rationale": f"Confirmed Double Bottom breakout above neckline {db['neckline']} with rising 50 SMA."
                    })
                    continue

            # B) Horizontal Resistance Breakout
            broken_res = [lvl for lvl in all_levels if prev_c <= lvl < c]
            if broken_res and bullish_candle:
                res_lvl = broken_res[-1]
                sl = round(min(l, res_lvl) - ATR_SL_BUFFER_MULT * atr, 2)
                targets = _compute_targets_and_rr("BUY", c, sl, sr_levels)
                if targets:
                    triggers.append({
                        "trigger_date": bar_date,
                        "symbol": symbol,
                        "signal": "BUY",
                        "setup": "RESISTANCE_BREAKOUT",
                        "entry": round(c, 2),
                        "sl": sl,
                        "target_1": targets[0],
                        "target_2": targets[1],
                        "rr": targets[2],
                        "rsi": round(rsi, 1),
                        "rationale": f"Daily close broke above resistance {res_lvl} in an uptrend (50 SMA {sma50_slope})."
                    })
                    continue

            # C) Pullback Bounce off 20 EMA / 50 SMA / Support Zone
            near_support = any(abs(l - lvl) / lvl <= 0.012 and c > lvl for lvl in all_levels)
            touched_ma = (l <= ema20 * 1.008 and c > ema20) or (l <= sma50 * 1.008 and c > sma50)
            if (near_support or touched_ma) and bullish_candle and rsi <= 66:
                sl = round(min(l, ema20, sma50) - ATR_SL_BUFFER_MULT * atr, 2)
                targets = _compute_targets_and_rr("BUY", c, sl, sr_levels)
                if targets:
                    setup_name = "SUPPORT_BOUNCE" if near_support else "PULLBACK_EMA_BOUNCE"
                    triggers.append({
                        "trigger_date": bar_date,
                        "symbol": symbol,
                        "signal": "BUY",
                        "setup": setup_name,
                        "entry": round(c, 2),
                        "sl": sl,
                        "target_1": targets[0],
                        "target_2": targets[1],
                        "rr": targets[2],
                        "rsi": round(rsi, 1),
                        "rationale": f"Bullish daily bounce from dynamic/horizontal support (20 EMA {ema20:.2f} / 50 SMA {sma50:.2f})."
                    })
                    continue

        # ------------------------------------------------------------------
        # 2. BEARISH SETUPS (Requires price < 50 SMA & non-rising 50 SMA)
        # ------------------------------------------------------------------
        if c < sma50 and "RISING" not in sma50_slope and below_200 and 27 <= rsi <= 55:
            # A) Confirmed Double Top Neckline Breakdown
            dt = pattern_analysis.get("double_top")
            if dt and i == n - 1 and c < dt["neckline"] and prev_c >= dt["neckline"] and bearish_candle:
                sl = round(max(h, dt["neckline"]) + ATR_SL_BUFFER_MULT * atr, 2)
                targets = _compute_targets_and_rr("SELL", c, sl, sr_levels)
                if targets:
                    triggers.append({
                        "trigger_date": bar_date,
                        "symbol": symbol,
                        "signal": "SELL",
                        "setup": "DOUBLE_TOP_BREAKDOWN",
                        "entry": round(c, 2),
                        "sl": sl,
                        "target_1": targets[0],
                        "target_2": targets[1],
                        "rr": targets[2],
                        "rsi": round(rsi, 1),
                        "rationale": f"Confirmed Double Top breakdown below neckline {dt['neckline']} with falling 50 SMA."
                    })
                    continue

            # B) Horizontal Support Breakdown
            broken_sup = [lvl for lvl in all_levels if prev_c >= lvl > c]
            if broken_sup and bearish_candle:
                sup_lvl = broken_sup[0]
                sl = round(max(h, sup_lvl) + ATR_SL_BUFFER_MULT * atr, 2)
                targets = _compute_targets_and_rr("SELL", c, sl, sr_levels)
                if targets:
                    triggers.append({
                        "trigger_date": bar_date,
                        "symbol": symbol,
                        "signal": "SELL",
                        "setup": "SUPPORT_BREAKDOWN",
                        "entry": round(c, 2),
                        "sl": sl,
                        "target_1": targets[0],
                        "target_2": targets[1],
                        "rr": targets[2],
                        "rsi": round(rsi, 1),
                        "rationale": f"Daily close broke below support {sup_lvl} in a downtrend (50 SMA {sma50_slope})."
                    })
                    continue

            # C) Rejection from Falling 20 EMA / 50 SMA / Overhead Resistance
            near_res = any(abs(h - lvl) / lvl <= 0.012 and c < lvl for lvl in all_levels)
            rejected_ma = (h >= ema20 * 0.992 and c < ema20) or (h >= sma50 * 0.992 and c < sma50)
            if (near_res or rejected_ma) and bearish_candle and rsi >= 34:
                sl = round(max(h, ema20, sma50) + ATR_SL_BUFFER_MULT * atr, 2)
                targets = _compute_targets_and_rr("SELL", c, sl, sr_levels)
                if targets:
                    setup_name = "RESISTANCE_REJECTION" if near_res else "SMA_RESISTANCE_REJECTION"
                    triggers.append({
                        "trigger_date": bar_date,
                        "symbol": symbol,
                        "signal": "SELL",
                        "setup": setup_name,
                        "entry": round(c, 2),
                        "sl": sl,
                        "target_1": targets[0],
                        "target_2": targets[1],
                        "rr": targets[2],
                        "rsi": round(rsi, 1),
                        "rationale": f"Bearish rejection off overhead resistance / falling MAs (20 EMA {ema20:.2f} / 50 SMA {sma50:.2f})."
                    })
                    continue

    # Build current actionable summary for the symbol
    if triggers:
        latest_trig = triggers[-1]
        current_stance = {
            "signal": latest_trig["signal"],
            "setup": latest_trig["setup"],
            "trigger_date": latest_trig["trigger_date"],
            "entry": latest_trig["entry"],
            "sl": latest_trig["sl"],
            "target_1": latest_trig["target_1"],
            "target_2": latest_trig["target_2"],
            "rr": latest_trig["rr"],
            "rationale": latest_trig["rationale"]
        }
    else:
        curr_close = float(lookback_df["Close"].iloc[-1])
        sma50_curr = float(lookback_df["SMA_50"].iloc[-1])
        rsi_curr = float(lookback_df["RSI_14"].iloc[-1])
        if curr_close > sma50_curr and "RISING" in sma50_slope and rsi_curr > 70:
            wait_reason = f"Uptrend intact, but RSI ({rsi_curr:.1f}) is overbought — wait for pullback toward 20 EMA ({ma_analysis['ema_20']})."
        elif curr_close > sma50_curr and "FALLING" in sma50_slope:
            wait_reason = f"Counter-trend bounce above 50 SMA ({sma50_curr:.2f}), but 50 SMA is still {sma50_slope} — wait for slope turn or pullback confirmation."
        elif curr_close < sma50_curr and "RISING" in sma50_slope:
            wait_reason = f"Pullback below rising 50 SMA ({sma50_curr:.2f}) — wait for bullish reclaim candle before entering."
        else:
            wait_reason = "No clean S&R breakout, pullback bounce, or pattern trigger on the latest daily bars."

        current_stance = {
            "signal": "WAIT",
            "setup": "NO_ACTIVE_TRIGGER",
            "trigger_date": lookback_df.index[-1].strftime("%Y-%m-%d"),
            "entry": None,
            "sl": None,
            "target_1": None,
            "target_2": None,
            "rr": None,
            "rationale": wait_reason
        }

    return current_stance, triggers


# ==============================================================================
# PER-SYMBOL PROCESSING & CHART RENDERING
# ==============================================================================
def process_daily_symbol(symbol: str, groups: list, data_dir: str, out_dir: str, run_cfg: dict) -> dict:
    s_name = safe_name(symbol)
    df, raw_csv_path, delta_csv_path = load_combined_daily_df(s_name, data_dir)

    if run_cfg["mode"] == "BACKTEST" and run_cfg["backtest_last_date"]:
        cutoff_ts = pd.Timestamp(str(run_cfg["backtest_last_date"]).strip()).normalize()
        df = df[df.index <= cutoff_ts]
        if df.empty:
            raise ValueError(f"No daily data available at or before {cutoff_ts.strftime('%Y-%m-%d')}")

    if len(df) < SMA_MID + 15:
        raise ValueError(f"Insufficient daily rows ({len(df)}) to compute indicators")

    df["EMA_20"] = df["Close"].ewm(span=EMA_FAST, adjust=False).mean()
    df["SMA_50"] = df["Close"].rolling(window=SMA_MID).mean()
    df["SMA_200"] = df["Close"].rolling(window=SMA_SLOW).mean()
    df["RSI_14"] = compute_rsi(df["Close"], period=RSI_PERIOD)
    df["Vol_SMA_20"] = df["Volume"].rolling(window=VOL_SMA_PERIOD).mean()
    df["ATR_14"] = compute_atr(df, period=ATR_PERIOD)
    df["ADX_14"] = compute_adx(df, period=14)

    ema12 = df["Close"].ewm(span=12, adjust=False).mean()
    ema26 = df["Close"].ewm(span=26, adjust=False).mean()
    df["MACD"] = ema12 - ema26
    df["MACD_Signal"] = df["MACD"].ewm(span=9, adjust=False).mean()
    df["MACD_Hist"] = df["MACD"] - df["MACD_Signal"]

    valid_df = df.dropna(subset=["SMA_50", "RSI_14"]).copy()
    lookback_df = valid_df.tail(ANALYSIS_LOOKBACK_DAYS).copy()
    chart_df = lookback_df.tail(CHART_CANDLES).copy()

    sr_levels = detect_support_resistance(lookback_df)
    ma_analysis = analyze_ma_and_50sma_slope(lookback_df)
    rsi_analysis = analyze_rsi_trend(lookback_df)
    vol_analysis = analyze_volume_trend(lookback_df)
    pattern_analysis = detect_chart_patterns_and_ath(df, lookback_df)
    mom_vol_analysis = analyze_momentum_and_volatility(lookback_df)
    trade_stance, recent_triggers = evaluate_daily_trade_signals(
        symbol=symbol,
        lookback_df=lookback_df,
        sr_levels=sr_levels,
        ma_analysis=ma_analysis,
        pattern_analysis=pattern_analysis,
        trigger_days=run_cfg["trigger_lookback_days"]
    )

    out_csv_filename = f"{s_name}_daily.csv"
    out_csv_path = os.path.join(out_dir, out_csv_filename)
    lookback_df.tail(EXPORT_CSV_ROWS).round(2).to_csv(out_csv_path)

    png_filename = f"{s_name}_daily_chart.png"
    png_path = os.path.join(out_dir, png_filename)

    has_volume = bool(chart_df["Volume"].sum() > 0)
    rsi_panel_idx = 2 if has_volume else 1

    rsi_trend_series = pd.Series(np.nan, index=chart_df.index)
    if len(chart_df) >= 14:
        y_rsi = chart_df["RSI_14"].tail(14).values
        x_rsi = np.arange(14)
        coeffs = np.polyfit(x_rsi, y_rsi, 1)
        rsi_trend_series.iloc[-14:] = np.polyval(coeffs, x_rsi)

    add_plots = [
        mpf.make_addplot(chart_df["EMA_20"], panel=0, color="#FF9800", width=1.1, label=f"{EMA_FAST} EMA"),
        mpf.make_addplot(chart_df["SMA_50"], panel=0, color="#2962FF", width=1.5, label=f"{SMA_MID} SMA"),
    ]
    if chart_df["SMA_200"].notna().sum() > 5:
        add_plots.append(
            mpf.make_addplot(chart_df["SMA_200"], panel=0, color="#111827", width=1.6, linestyle="--", label=f"{SMA_SLOW} SMA")
        )

    top_markers = pd.Series(np.nan, index=chart_df.index)
    bot_markers = pd.Series(np.nan, index=chart_df.index)
    ath_markers = pd.Series(np.nan, index=chart_df.index)
    price_span = float(chart_df["High"].max() - chart_df["Low"].min()) or 1.0

    for kind, m_date, m_price in pattern_analysis["chart_markers"]:
        if m_date in chart_df.index:
            if kind == "TOP":
                top_markers.loc[m_date] = m_price + 0.025 * price_span
            elif kind == "BOTTOM":
                bot_markers.loc[m_date] = m_price - 0.025 * price_span
            elif kind == "ATH":
                ath_markers.loc[m_date] = m_price + 0.035 * price_span

    if top_markers.notna().any():
        add_plots.append(mpf.make_addplot(top_markers, panel=0, type="scatter", marker="v", markersize=70, color="#D32F2F"))
    if bot_markers.notna().any():
        add_plots.append(mpf.make_addplot(bot_markers, panel=0, type="scatter", marker="^", markersize=70, color="#00796B"))
    if ath_markers.notna().any():
        add_plots.append(mpf.make_addplot(ath_markers, panel=0, type="scatter", marker="*", markersize=110, color="#F59E0B"))

    if has_volume and chart_df["Vol_SMA_20"].notna().sum() > 5:
        add_plots.append(
            mpf.make_addplot(chart_df["Vol_SMA_20"], panel=1, color="#1E88E5", width=1.1)
        )

    add_plots.extend([
        mpf.make_addplot(chart_df["RSI_14"], panel=rsi_panel_idx, color="#7E57C2", width=1.3, ylabel=f"RSI ({RSI_PERIOD})"),
        mpf.make_addplot(rsi_trend_series, panel=rsi_panel_idx, color="#E91E63", linestyle="--", width=1.3),
        mpf.make_addplot([70] * len(chart_df), panel=rsi_panel_idx, color="#B0BEC5", linestyle="--", width=0.8),
        mpf.make_addplot([30] * len(chart_df), panel=rsi_panel_idx, color="#B0BEC5", linestyle="--", width=0.8),
    ])

    hlines_dict = dict(
        hlines=[item["level"] for item in sr_levels],
        colors=["#0D9488" if item["role"] == "SUPPORT" else "#9333EA" for item in sr_levels],
        linestyle="-.",
        linewidths=1.0,
        alpha=0.85
    ) if sr_levels else None

    mc = mpf.make_marketcolors(up="#089981", down="#F23645", edge="inherit", wick="inherit", volume="inherit")
    style = mpf.make_mpf_style(
        base_mpf_style="charles",
        marketcolors=mc,
        gridstyle=":",
        gridcolor="#E0E3EB",
        facecolor="white"
    )

    chart_title = (
        f"\n{symbol} [{trade_stance['signal']}] | DAILY ({run_cfg['mode']}) | "
        f"50 SMA: {ma_analysis['sma50_slope_label']} | RSI: {rsi_analysis['current']} ({rsi_analysis['trend_label']})"
    )

    plot_kwargs = dict(
        type="candle",
        style=style,
        title=chart_title,
        ylabel="Price",
        volume=has_volume,
        ylabel_lower="Volume" if has_volume else "",
        addplot=add_plots,
        panel_ratios=(4, 1.2, 1.3) if has_volume else (3.5, 1.3),
        figratio=(16, 10),
        figscale=1.2,
        datetime_format="%d %b %y",
        xrotation=15,
        savefig=dict(fname=png_path, dpi=150, bbox_inches="tight")
    )
    if hlines_dict:
        plot_kwargs["hlines"] = hlines_dict

    mpf.plot(chart_df, **plot_kwargs)

    latest = lookback_df.iloc[-1]
    latest_date_str = lookback_df.index[-1].strftime("%Y-%m-%d")
    json_filename = f"{s_name}_daily_state.json"
    json_path = os.path.join(out_dir, json_filename)

    clean_patterns = {k: v for k, v in pattern_analysis.items() if k != "chart_markers"}

    state_payload = {
        "mode": run_cfg["mode"],
        "symbol": symbol,
        "safe_symbol": s_name,
        "groups": groups,
        "timeframe": "1d",
        "latest_session": {
            "date": latest_date_str,
            "open": round(float(latest["Open"]), 2),
            "high": round(float(latest["High"]), 2),
            "low": round(float(latest["Low"]), 2),
            "close": round(float(latest["Close"]), 2),
            "day_change_pct": mom_vol_analysis["day_change_pct"],
            "volume": int(latest["Volume"])
        },
        "trade_recommendation": trade_stance,
        "recent_triggers": recent_triggers,
        "moving_averages": ma_analysis,
        "rsi_analysis": rsi_analysis,
        "volume_analysis": vol_analysis,
        "patterns_and_ath": clean_patterns,
        "momentum_and_volatility": mom_vol_analysis,
        "support_resistance_levels": sr_levels,
        "artifacts": {
            "csv_filename": out_csv_filename,
            "chart_png_filename": png_filename,
            "json_filename": json_filename,
            "raw_csv_path": os.path.abspath(raw_csv_path),
            "delta_csv_path": os.path.abspath(delta_csv_path) if delta_csv_path else None,
            "csv_path": os.path.abspath(out_csv_path),
            "chart_png_path": os.path.abspath(png_path),
            "json_path": os.path.abspath(json_path)
        }
    }

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(state_payload, f, indent=2)

    return state_payload


# ==============================================================================
# HTML TECHNICAL ANALYSIS & TRADE SIGNAL DASHBOARD
# ==============================================================================
def generate_daily_html_dashboard(states: list, all_triggers: list, out_dir: str, generated_at: str, run_cfg: dict) -> str:
    ordered_states = sorted(states, key=lambda s: s["symbol"])

    # Actionable Signal Pills
    buy_states = [s for s in ordered_states if s["trade_recommendation"]["signal"] == "BUY"]
    sell_states = [s for s in ordered_states if s["trade_recommendation"]["signal"] == "SELL"]
    ath_highlights = [s for s in ordered_states if s["patterns_and_ath"]["days_since_ath"] <= ATH_RECENT_DAYS]
    pattern_highlights = [
        s for s in ordered_states
        if s["patterns_and_ath"]["double_top"] is not None or s["patterns_and_ath"]["double_bottom"] is not None
    ]

    def build_pills(items, pill_cls, label_fn):
        if not items:
            return '<span class="muted">None detected in active watchlist.</span>'
        return "\n".join(
            f'<a class="pill-link {pill_cls}" href="#card-{html.escape(s["safe_symbol"])}">{html.escape(label_fn(s))}</a>'
            for s in items
        )

    buy_pills_html = build_pills(
        buy_states,
        "pill-buy",
        lambda s: f"{s['symbol']} ({s['trade_recommendation']['setup']} @ {s['trade_recommendation']['entry']})"
    )
    sell_pills_html = build_pills(
        sell_states,
        "pill-sell",
        lambda s: f"{s['symbol']} ({s['trade_recommendation']['setup']} @ {s['trade_recommendation']['entry']})"
    )
    ath_pills_html = build_pills(
        ath_highlights,
        "pill-ath",
        lambda s: f"{s['symbol']} (ATH {s['patterns_and_ath']['ath_price']} | {s['patterns_and_ath']['days_since_ath']}D ago)"
    )
    pat_pills_html = build_pills(
        pattern_highlights,
        "pill-pat",
        lambda s: (
            f"{s['symbol']} ("
            + ("Double Top" if s["patterns_and_ath"]["double_top"] else "")
            + (" & " if s["patterns_and_ath"]["double_top"] and s["patterns_and_ath"]["double_bottom"] else "")
            + ("Double Bottom" if s["patterns_and_ath"]["double_bottom"] else "")
            + ")"
        )
    )
    all_pills_html = "\n".join(
        f'<a class="pill-link" href="#card-{html.escape(s["safe_symbol"])}">{html.escape(s["symbol"])} '
        f'<span class="mini-tag">[{html.escape(s["trade_recommendation"]["signal"])}]</span></a>'
        for s in ordered_states
    )

    # Actionable Triggers Summary Table
    if all_triggers:
        trig_rows = []
        for t in all_triggers:
            sig_cls = "pos" if t["signal"] == "BUY" else "neg"
            anchor = html.escape(safe_name(t["symbol"]))
            trig_rows.append(
                f"<tr>"
                f"<td>{html.escape(t['trigger_date'])}</td>"
                f"<td><a href='#card-{anchor}'><strong>{html.escape(t['symbol'])}</strong></a></td>"
                f"<td class='{sig_cls}'>{html.escape(t['signal'])}</td>"
                f"<td>{html.escape(t['setup'])}</td>"
                f"<td>{t['entry']}</td>"
                f"<td>{t['sl']}</td>"
                f"<td>{t['target_1']}</td>"
                f"<td>{t['target_2']}</td>"
                f"<td>{t['rr']}</td>"
                f"</tr>"
            )
        triggers_table_html = f"""
        <table class="metrics-table" style="margin-top:8px;">
          <thead>
            <tr>
              <th>Trigger Date</th><th>Symbol</th><th>Signal</th><th>Setup</th>
              <th>Entry</th><th>Stop Loss</th><th>Target 1</th><th>Target 2</th><th>R:R</th>
            </tr>
          </thead>
          <tbody>{"".join(trig_rows)}</tbody>
        </table>
        """
    else:
        triggers_table_html = '<div class="muted" style="margin-top:6px;">No actionable daily triggers fired within the lookback window.</div>'

    cards_html = []
    for s in ordered_states:
        sym_esc = html.escape(s["symbol"])
        anchor = html.escape(s["safe_symbol"])
        groups_esc = html.escape(", ".join(s["groups"]))
        ls = s["latest_session"]
        tr = s["trade_recommendation"]
        ma = s["moving_averages"]
        rsi = s["rsi_analysis"]
        vol = s["volume_analysis"]
        pat = s["patterns_and_ath"]
        mv = s["momentum_and_volatility"]

        png_rel = html.escape(s["artifacts"]["chart_png_filename"])
        csv_rel = html.escape(s["artifacts"]["csv_filename"])

        supports = [x for x in s["support_resistance_levels"] if x["role"] == "SUPPORT"]
        resistances = [x for x in s["support_resistance_levels"] if x["role"] == "RESISTANCE"]

        sup_text = ", ".join(f"{x['level']} ({x['touches']}t, {x['distance_pct']:+.1f}%)" for x in supports) or "None in window"
        res_text = ", ".join(f"{x['level']} ({x['touches']}t, {x['distance_pct']:+.1f}%)" for x in resistances) or "None above price"

        patterns_li = "".join(f"<li>{html.escape(p)}</li>" for p in pat["patterns_list"])
        chg_cls = "pos" if ls["day_change_pct"] >= 0 else "neg"

        if tr["signal"] == "BUY":
            card_cls = "card card-buy"
            badge_cls = "badge-buy"
            trade_box_html = (
                f"<strong>Setup:</strong> {html.escape(tr['setup'])} ({html.escape(tr['trigger_date'])}) &bull; "
                f"<strong>Entry:</strong> {tr['entry']} &bull; "
                f"<strong>Stop Loss:</strong> {tr['sl']} &bull; "
                f"<strong>Target 1:</strong> {tr['target_1']} &bull; "
                f"<strong>Target 2:</strong> {tr['target_2']} &bull; "
                f"<strong>R:R:</strong> {tr['rr']}<br>"
                f"<span class='obs-detail'>{html.escape(tr['rationale'])}</span>"
            )
        elif tr["signal"] == "SELL":
            card_cls = "card card-sell"
            badge_cls = "badge-sell"
            trade_box_html = (
                f"<strong>Setup:</strong> {html.escape(tr['setup'])} ({html.escape(tr['trigger_date'])}) &bull; "
                f"<strong>Entry:</strong> {tr['entry']} &bull; "
                f"<strong>Stop Loss:</strong> {tr['sl']} &bull; "
                f"<strong>Target 1:</strong> {tr['target_1']} &bull; "
                f"<strong>Target 2:</strong> {tr['target_2']} &bull; "
                f"<strong>R:R:</strong> {tr['rr']}<br>"
                f"<span class='obs-detail'>{html.escape(tr['rationale'])}</span>"
            )
        else:
            card_cls = "card"
            badge_cls = "badge-wait"
            trade_box_html = f"<strong>Status:</strong> WAIT &mdash; {html.escape(tr['rationale'])}"

        cards_html.append(f"""
        <section class="{card_cls}" id="card-{anchor}">
          <div class="card-header">
            <div>
              <h2>{sym_esc} <span class="badge {badge_cls}">{html.escape(tr['signal'])}</span> <span class="group-tag">{groups_esc}</span></h2>
              <div class="sub-meta">
                Session: <strong>{html.escape(ls['date'])}</strong> &bull;
                Close: <strong>{ls['close']}</strong> (<span class="{chg_cls}">{ls['day_change_pct']:+.2f}%</span>) &bull;
                <a href="{png_rel}" target="_blank">Open PNG</a> &bull;
                <a href="{csv_rel}" target="_blank">Download CSV</a>
              </div>
            </div>
            <div class="header-right">
              <span class="tag-pill">50 SMA: {html.escape(ma['sma50_slope_label'])}</span>
              <span class="tag-pill">RSI: {rsi['current']} ({html.escape(rsi['trend_label'])})</span>
              <a class="top-link" href="#top">&uarr; Top</a>
            </div>
          </div>

          <div class="chart-wrap">
            <img src="{png_rel}" alt="{sym_esc} Daily Chart" loading="lazy">
          </div>

          <div class="analysis-grid">
            <div class="obs-box full-span">
              <div class="obs-title">Actionable Daily Trade Setup</div>
              <p>{trade_box_html}</p>
            </div>

            <div class="obs-box">
              <div class="obs-title">1. Moving Averages &amp; 50 SMA Slope</div>
              <p>{html.escape(ma['summary'])}</p>
              <div class="obs-detail">
                20 EMA: <strong>{ma['ema_20']}</strong> ({ma['dist_ema20_pct']:+.2f}%) &bull;
                50 SMA: <strong>{ma['sma_50']}</strong> ({ma['dist_sma50_pct']:+.2f}%) &bull;
                200 SMA: <strong>{ma['sma_200'] if ma['sma_200'] is not None else 'N/A'}</strong>
                {f"({ma['dist_sma200_pct']:+.2f}%)" if ma['dist_sma200_pct'] is not None else ""} &bull;
                Cross: {html.escape(ma['ma_crossover_event'])}
              </div>
            </div>

            <div class="obs-box">
              <div class="obs-title">2. RSI (14) Trend &amp; Divergence</div>
              <p>{html.escape(rsi['summary'])}</p>
            </div>

            <div class="obs-box">
              <div class="obs-title">3. Volume Trend &amp; Participation</div>
              <p>{html.escape(vol['summary'])}</p>
            </div>

            <div class="obs-box">
              <div class="obs-title">4. All-Time High &amp; 52-Week Context</div>
              <p><strong>ATH Status:</strong> {html.escape(pat['ath_status'])}</p>
              <div class="obs-detail">
                52W High: <strong>{pat['high_52w']}</strong> ({pat['pct_from_52w_high']:+.2f}%) &bull;
                52W Low: <strong>{pat['low_52w']}</strong> ({pat['pct_from_52w_low']:+.2f}%)
              </div>
            </div>

            <div class="obs-box full-span">
              <div class="obs-title">5. Detected Chart Patterns &amp; Price Action Structure</div>
              <ul class="pat-list">{patterns_li}</ul>
            </div>

            <div class="obs-box full-span">
              <div class="obs-title">6. Key Technical Levels, Trend Strength &amp; Volatility</div>
              <table class="metrics-table">
                <tr>
                  <th>Resistance Zones</th><td colspan="2">{html.escape(res_text)}</td>
                  <th>Support Zones</th><td colspan="2">{html.escape(sup_text)}</td>
                </tr>
                <tr>
                  <th>ATR (14)</th><td>{mv['atr_14']} ({mv['atr_14_pct']}%)</td>
                  <th>ADX (14)</th><td>{html.escape(mv['adx_regime'])}</td>
                  <th>MACD (12,26,9)</th><td>{html.escape(mv['macd_state'])}</td>
                </tr>
              </table>
            </div>
          </div>
        </section>
        """)

    cutoff_label = (
        "Latest Available (LIVE)"
        if run_cfg["mode"] == "LIVE"
        else str(run_cfg.get("backtest_last_date") or "Latest")
    )
    cfg_summary = (
        f"Mode: {run_cfg['mode']} | Cutoff: {cutoff_label} | Trigger Window: Last {run_cfg['trigger_lookback_days']}D | "
        f"Lookback: {run_cfg['analysis_lookback_days']}D | MAs: {EMA_FAST} EMA / {SMA_MID} SMA / {SMA_SLOW} SMA | "
        f"Out: {run_cfg['output_dir']}"
    )

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>[{html.escape(run_cfg['mode'])}] Daily Technical Analysis &amp; Trade Signals</title>
  <style>
    :root {{
      --bg: #f4f6f9;
      --card: #ffffff;
      --text: #1e293b;
      --muted: #64748b;
      --border: #e2e8f0;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif;
      background: var(--bg);
      color: var(--text);
      margin: 0;
      padding: 14px;
      line-height: 1.48;
    }}
    .container {{ max-width: 1180px; margin: 0 auto; }}
    .nav-panel {{
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 16px;
      margin-bottom: 22px;
      box-shadow: 0 1px 3px rgba(0,0,0,0.05);
    }}
    .nav-panel h1 {{ margin: 0 0 4px 0; font-size: 1.32rem; }}
    .timestamp {{ color: var(--muted); font-size: 0.85rem; margin-bottom: 6px; }}
    .cfg-bar {{
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 0.78rem;
      background: #f8fafc;
      border: 1px solid var(--border);
      padding: 6px 10px;
      border-radius: 6px;
      color: #334155;
      margin-bottom: 12px;
    }}
    .nav-section {{ margin-top: 12px; }}
    .nav-title {{
      font-size: 0.8rem;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: var(--muted);
      margin-bottom: 6px;
    }}
    .pill-wrap {{ display: flex; flex-wrap: wrap; gap: 6px; }}
    .pill-link {{
      text-decoration: none;
      font-size: 0.82rem;
      padding: 4px 10px;
      border-radius: 6px;
      border: 1px solid var(--border);
      color: var(--text);
      background: #fff;
    }}
    .pill-link:hover {{ background: #f1f5f9; }}
    .pill-buy {{ background: #dcfce7; border-color: #86efac; color: #166534; font-weight: 600; }}
    .pill-sell {{ background: #fee2e2; border-color: #fca5a5; color: #991b1b; font-weight: 600; }}
    .pill-ath {{ background: #fef3c7; border-color: #fcd34d; color: #92400e; }}
    .pill-pat {{ background: #e0e7ff; border-color: #a5b4fc; color: #3730a3; }}
    .mini-tag {{ font-size: 0.72rem; color: var(--muted); }}
    .card {{
      background: var(--card);
      border: 1px solid var(--border);
      border-left: 5px solid #94a3b8;
      border-radius: 10px;
      padding: 16px;
      margin-bottom: 24px;
      box-shadow: 0 1px 3px rgba(0,0,0,0.05);
    }}
    .card-buy {{ border-left-color: #089981; }}
    .card-sell {{ border-left-color: #f23645; }}
    .badge {{
      font-size: 0.75rem;
      font-weight: 700;
      padding: 2px 8px;
      border-radius: 5px;
      vertical-align: middle;
    }}
    .badge-buy {{ background: #dcfce7; color: #166534; }}
    .badge-sell {{ background: #fee2e2; color: #991b1b; }}
    .badge-wait {{ background: #f1f5f9; color: #475569; }}
    .card-header {{
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      flex-wrap: wrap;
      gap: 8px;
      margin-bottom: 12px;
    }}
    .card-header h2 {{ margin: 0; font-size: 1.18rem; }}
    .group-tag {{
      font-size: 0.74rem;
      font-weight: 600;
      background: #e2e8f0;
      color: #334155;
      padding: 2px 7px;
      border-radius: 4px;
    }}
    .sub-meta {{ font-size: 0.82rem; color: var(--muted); margin-top: 3px; }}
    .sub-meta a {{ color: #2563eb; text-decoration: none; }}
    .pos {{ color: #089981; font-weight: 600; }}
    .neg {{ color: #f23645; font-weight: 600; }}
    .header-right {{ display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }}
    .tag-pill {{
      font-size: 0.78rem;
      font-weight: 600;
      background: #f1f5f9;
      border: 1px solid var(--border);
      padding: 3px 9px;
      border-radius: 999px;
      color: #334155;
    }}
    .top-link {{ font-size: 0.8rem; color: var(--muted); text-decoration: none; }}
    .chart-wrap img {{
      width: 100%;
      height: auto;
      border: 1px solid var(--border);
      border-radius: 6px;
      display: block;
    }}
    .analysis-grid {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 10px;
      margin-top: 14px;
    }}
    .obs-box {{
      background: #f8fafc;
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 10px 12px;
      font-size: 0.86rem;
    }}
    .obs-box.full-span {{ grid-column: 1 / -1; }}
    .obs-title {{
      font-weight: 700;
      font-size: 0.83rem;
      color: #0f172a;
      margin-bottom: 4px;
      text-transform: uppercase;
      letter-spacing: 0.02em;
    }}
    .obs-box p {{ margin: 0; color: #334155; }}
    .obs-detail {{ margin-top: 5px; font-size: 0.8rem; color: #475569; }}
    .pat-list {{ margin: 4px 0 0 18px; padding: 0; color: #334155; }}
    .metrics-table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 0.83rem;
      background: #fff;
      margin-top: 4px;
    }}
    .metrics-table th, .metrics-table td {{
      border: 1px solid var(--border);
      padding: 6px 9px;
      text-align: left;
    }}
    .metrics-table th {{ background: #f1f5f9; color: var(--muted); font-weight: 600; }}
    .metrics-table a {{ color: #1d4ed8; text-decoration: none; }}
    @media (max-width: 780px) {{
      .analysis-grid {{ grid-template-columns: 1fr; }}
    }}
  </style>
</head>
<body id="top">
  <div class="container">
    <div class="nav-panel">
      <h1>Daily Technical Analysis &amp; Actionable Trade Signals Dashboard</h1>
      <div class="timestamp">Generated at: {html.escape(generated_at)} &bull; Symbols Analyzed: {len(ordered_states)} &bull; Actionable Signals: {len(buy_states)} BUY, {len(sell_states)} SELL</div>
      <div class="cfg-bar">{html.escape(cfg_summary)}</div>

      <div class="nav-section">
        <div class="nav-title">Actionable BUY Signals ({len(buy_states)})</div>
        <div class="pill-wrap">{buy_pills_html}</div>
      </div>

      <div class="nav-section">
        <div class="nav-title">Actionable SELL Signals ({len(sell_states)})</div>
        <div class="pill-wrap">{sell_pills_html}</div>
      </div>

      <div class="nav-section">
        <div class="nav-title">Recent Daily Trade Triggers ({len(all_triggers)})</div>
        {triggers_table_html}
      </div>

      <div class="nav-section">
        <div class="nav-title">All-Time High Touched Today / Within {ATH_RECENT_DAYS} Sessions ({len(ath_highlights)})</div>
        <div class="pill-wrap">{ath_pills_html}</div>
      </div>

      <div class="nav-section">
        <div class="nav-title">Double Top / Double Bottom Detections ({len(pattern_highlights)})</div>
        <div class="pill-wrap">{pat_pills_html}</div>
      </div>

      <div class="nav-section">
        <div class="nav-title">All Symbols ({len(ordered_states)})</div>
        <div class="pill-wrap">{all_pills_html}</div>
      </div>
    </div>

    {"".join(cards_html)}
  </div>
</body>
</html>
"""

    html_path = os.path.join(out_dir, HTML_FILENAME)
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html_doc)
    return html_path


# ==============================================================================
# MAIN ENTRYPOINT
# ==============================================================================
def run_daily_analysis(mode_override: str | None = None, date_override: str | None = None):
    base_dir = os.path.dirname(os.path.abspath(__file__))
    config_path = os.path.join(base_dir, CONFIG_FILE)

    run_cfg = resolve_runtime_settings(mode_override, date_override)
    data_dir = os.path.join(base_dir, run_cfg["data_dir"])
    out_dir = os.path.join(base_dir, run_cfg["output_dir"])
    os.makedirs(out_dir, exist_ok=True)

    active_groups, symbols, symbol_to_groups = load_active_symbols(config_path)
    print(
        f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] "
        f"[{run_cfg['mode']}] Running Daily Technical & Trade Signal Analysis on {len(symbols)} symbols -> '{run_cfg['output_dir']}\\'..."
    )

    processed_at = datetime.now().astimezone().isoformat()
    manifest = {
        "mode": run_cfg["mode"],
        "generated_at_ist": processed_at,
        "parameters": run_cfg,
        "active_groups": active_groups,
        "total_symbols": len(symbols),
        "succeeded": [],
        "failed": []
    }

    all_triggers = []

    for symbol in symbols:
        try:
            state = process_daily_symbol(symbol, symbol_to_groups[symbol], data_dir, out_dir, run_cfg)
            manifest["succeeded"].append(state)
            all_triggers.extend(state["recent_triggers"])
        except Exception as exc:
            manifest["failed"].append({"symbol": symbol, "error": str(exc)})
            print(f"  [ERROR] {symbol}: {exc}")

    # Sort triggers chronologically, then alphabetically by symbol
    all_triggers.sort(key=lambda t: (t["trigger_date"], t["symbol"]))

    manifest_path = os.path.join(out_dir, "daily_master_manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    signals_json_path = os.path.join(out_dir, SIGNALS_JSON_FILENAME)
    with open(signals_json_path, "w", encoding="utf-8") as f:
        json.dump({
            "mode": run_cfg["mode"],
            "generated_at_ist": processed_at,
            "trigger_lookback_days": run_cfg["trigger_lookback_days"],
            "total_triggers": len(all_triggers),
            "triggers": all_triggers
        }, f, indent=2)

    html_path = generate_daily_html_dashboard(manifest["succeeded"], all_triggers, out_dir, processed_at, run_cfg)

    print("\n" + "=" * 124)
    print(f"[{run_cfg['mode']}] DAILY TECHNICAL SUMMARY ({len(manifest['succeeded'])}/{len(symbols)} symbols | Output: {run_cfg['output_dir']})")
    print("=" * 124)
    print(f"{'SYMBOL':<14} {'STANCE':<7} {'CLOSE':>9} {'50 SMA SLOPE':<18} {'RSI(14)':>8} {'RSI TREND':<12} {'VOL TREND':<12} {'ATH / KEY PATTERN'}")
    print("-" * 124)
    for s in sorted(manifest["succeeded"], key=lambda x: x["symbol"]):
        ls = s["latest_session"]
        tr = s["trade_recommendation"]
        ma = s["moving_averages"]
        rsi = s["rsi_analysis"]
        vol = s["volume_analysis"]
        pat = s["patterns_and_ath"]

        note_parts = []
        if pat["days_since_ath"] == 0:
            note_parts.append("ATH TODAY")
        elif pat["days_since_ath"] <= ATH_RECENT_DAYS:
            note_parts.append(f"ATH {pat['days_since_ath']}D ago")
        if pat["double_top"]:
            note_parts.append("Double Top")
        if pat["double_bottom"]:
            note_parts.append("Double Bottom")
        if not note_parts:
            note_parts.append(f"{pat['pct_from_ath']:+.1f}% from ATH")

        print(
            f"{s['symbol']:<14} {tr['signal']:<7} {ls['close']:>9.2f} {ma['sma50_slope_label']:<18} "
            f"{rsi['current']:>8.1f} {rsi['trend_label'].split()[0]:<12} "
            f"{vol['volume_trend_label'].split()[0]:<12} {', '.join(note_parts)}"
        )

    print("\n" + "=" * 116)
    print(
        f"[{run_cfg['mode']}] ACTIONABLE DAILY TRADE SIGNALS "
        f"({len(all_triggers)} triggers across last {run_cfg['trigger_lookback_days']} trading day(s) | Output: {run_cfg['output_dir']})"
    )
    print("=" * 116)
    print(f"{'TRIGGER DATE':<14} {'SYMBOL':<14} {'SIGNAL':<6} {'SETUP':<26} {'ENTRY':>9} {'SL':>9} {'TARGET 1':>9} {'R:R':>5}")
    print("-" * 116)
    if all_triggers:
        for t in all_triggers:
            print(
                f"{t['trigger_date']:<14} {t['symbol']:<14} {t['signal']:<6} {t['setup']:<26} "
                f"{t['entry']:>9.2f} {t['sl']:>9.2f} {t['target_1']:>9.2f} {t['rr']:>5.2f}"
            )
    else:
        print("No actionable daily trade signals detected in the selected window.")
    print("=" * 116)
    print(f"HTML Dashboard : {html_path}")
    print(f"JSON Shortlist : {signals_json_path}")
    print(f"JSON Manifest  : {manifest_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Daily Technical Chart, Pattern & Trade Signal Analyzer")
    parser.add_argument(
        "--mode",
        choices=["live", "backtest", "LIVE", "BACKTEST"],
        default=None,
        help="Override RUN_MODE ('live' or 'backtest')"
    )
    parser.add_argument(
        "--date",
        default=None,
        help="Override BACKTEST_LAST_DATE (YYYY-MM-DD) when running in backtest mode"
    )
    args = parser.parse_args()
    run_daily_analysis(mode_override=args.mode, date_override=args.date)