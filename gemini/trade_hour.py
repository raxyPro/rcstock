import os
import sys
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
# TRADING & BACKTEST CONFIGURATION
# ==============================================================================
CONFIG_FILE = "symbols_config.json"

# Run Mode: "LIVE" or "BACKTEST"
#   - "LIVE"     -> Ignores BACKTEST_LAST_DATE / TIME, uses latest data, writes to output\live
#   - "BACKTEST" -> Applies BACKTEST_LAST_DATE / TIME, writes to output\backtest\<BACKTEST_SUBFOLDER>
RUN_MODE = "LIVE"
LIVE_TRIGGER_DAYS = 1                    # In LIVE mode, scan all 1H bars across the last N trading days (1 = today/latest day)

# Folders
DATA_DIR = os.path.join("data", "hourly")
BASE_OUTPUT_DIR = os.path.join("output", "hourly")
BACKTEST_SUBFOLDER = "bktest"             # Used only when RUN_MODE == "BACKTEST" -> output\backtest\02Nov
HTML_FILENAME = "dashboard.html"
USE_DELTA_DATA = True                    # True = merge <SYMBOL>_delta.csv with base <SYMBOL>.csv

# Date & Session Window Parameters
LOOKBACK_MONTHS = 2                      # Number of months to slice from the combined CSV
BACKTEST_LAST_DATE = "2026-09-01"        # Ignored in LIVE mode. e.g. "2026-11-11" or None
BACKTEST_LAST_TIME = "14:15"             # Ignored in LIVE mode. e.g. "12:15" (HH:MM in IST) or None
EXCLUDE_NSE_1515 = True                  # True = keep only 09:15 to 14:15 full 1H bars for NSE symbols

# Indicator & Chart Parameters
SMA_PERIOD = 50                          # Trend filter SMA period
RSI_PERIOD = 14                          # Momentum filter RSI period
CHART_CANDLES = 160                      # Candles displayed on PNG chart (within the sliced window)
EXPORT_CSV_ROWS = 250                    # Rows saved to processed <SYMBOL>_hourly.csv

# Support/Resistance & Rule Engine Thresholds
SR_WINDOW = 3                            # Pivot swing window (candles on each side)
SR_TOLERANCE_PCT = 0.003                 # 0.30% clustering tolerance for S&R levels
SR_MAX_LEVELS = 6                        # Max horizontal S&R lines plotted
SR_PROXIMITY_PCT = 0.004                 # 0.40% buffer for support bounce / SMA rejection
MIN_RR_RATIO = 1.5                       # Minimum Risk-to-Reward ratio to trigger a trade
# ==============================================================================


def resolve_runtime_settings(
    mode_override: str | None = None,
    live_days_override: int | None = None
) -> dict:
    """Resolves active mode, cutoff settings, and target output folder."""
    mode = (mode_override or RUN_MODE).strip().upper()
    if mode not in ("LIVE", "BACKTEST"):
        raise ValueError(f"Invalid RUN_MODE '{mode}'. Must be 'LIVE' or 'BACKTEST'.")

    eff_live_days = max(1, int(live_days_override if live_days_override is not None else LIVE_TRIGGER_DAYS))

    if mode == "LIVE":
        rel_out_dir = os.path.join(BASE_OUTPUT_DIR, "live")
        eff_last_date = None
        eff_last_time = None
    else:
        sub = str(BACKTEST_SUBFOLDER).strip()
        rel_out_dir = (
            os.path.join(BASE_OUTPUT_DIR, "backtest", sub)
            if sub
            else os.path.join(BASE_OUTPUT_DIR, "backtest")
        )
        eff_last_date = BACKTEST_LAST_DATE
        eff_last_time = BACKTEST_LAST_TIME

    return {
        "mode": mode,
        "live_trigger_days": eff_live_days if mode == "LIVE" else 1,
        "data_dir": DATA_DIR,
        "output_dir": rel_out_dir,
        "use_delta_data": USE_DELTA_DATA,
        "lookback_months": LOOKBACK_MONTHS,
        "backtest_last_date": eff_last_date,
        "backtest_last_time": eff_last_time,
        "exclude_nse_1515": EXCLUDE_NSE_1515,
        "sma_period": SMA_PERIOD,
        "rsi_period": RSI_PERIOD,
        "chart_candles": CHART_CANDLES,
        "sr_window": SR_WINDOW,
        "sr_tolerance_pct": SR_TOLERANCE_PCT,
        "sr_proximity_pct": SR_PROXIMITY_PCT,
        "min_rr_ratio": MIN_RR_RATIO,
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


def _read_single_hourly_csv(csv_path: str) -> pd.DataFrame:
    """Reads a base or delta CSV and normalizes its index to Timestamp_IST."""
    df = pd.read_csv(csv_path)

    ts_col = None
    for candidate in ("Timestamp_IST", "Datetime", "Date"):
        if candidate in df.columns:
            ts_col = candidate
            break
    if ts_col is None:
        ts_col = df.columns[0]

    df[ts_col] = pd.to_datetime(df[ts_col])
    if ts_col != "Timestamp_IST":
        df.rename(columns={ts_col: "Timestamp_IST"}, inplace=True)

    df.set_index("Timestamp_IST", inplace=True)
    return df


def load_combined_hourly_df(s_name: str, data_dir: str) -> tuple[pd.DataFrame, str, str | None]:
    """
    Loads base <s_name>.csv and merges <s_name>_delta.csv (or <s_name>_hourly_delta.csv)
    if USE_DELTA_DATA is enabled and the delta file exists.
    """
    raw_csv_path = os.path.join(data_dir, f"{s_name}.csv")
    if not os.path.exists(raw_csv_path):
        raise FileNotFoundError(f"Missing base data file: {raw_csv_path}")

    df_base = _read_single_hourly_csv(raw_csv_path)
    used_delta_path = None

    if USE_DELTA_DATA:
        delta_candidates = [
            os.path.join(data_dir, f"{s_name}_delta.csv"),
            os.path.join(data_dir, f"{s_name}_hourly_delta.csv"),
        ]
        for candidate_path in delta_candidates:
            if os.path.exists(candidate_path):
                df_delta = _read_single_hourly_csv(candidate_path)
                if not df_delta.empty:
                    if df_base.index.tz is not None and df_delta.index.tz is None:
                        df_delta.index = df_delta.index.tz_localize(df_base.index.tz)
                    elif df_base.index.tz is None and df_delta.index.tz is not None:
                        df_delta.index = df_delta.index.tz_convert("Asia/Kolkata").tz_localize(None)

                    df_base = pd.concat([df_base, df_delta])
                    used_delta_path = candidate_path
                break

    df_base.sort_index(inplace=True)
    df_base = df_base[~df_base.index.duplicated(keep="last")]
    df_base.dropna(subset=["Open", "High", "Low", "Close"], inplace=True)

    return df_base, raw_csv_path, used_delta_path


def compute_rsi(series: pd.Series, period: int = 14) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def compute_sma_slope(df_slice: pd.DataFrame) -> str:
    if len(df_slice) < 4:
        return "FLAT"
    latest_sma = float(df_slice["SMA_50"].iloc[-1])
    prev_sma = float(df_slice["SMA_50"].iloc[-4])
    pct_slope = ((latest_sma - prev_sma) / prev_sma) * 100
    if pct_slope > 0.03:
        return "RISING"
    elif pct_slope < -0.03:
        return "FALLING"
    return "FLAT"


def detect_support_resistance(
    df: pd.DataFrame,
    window: int = SR_WINDOW,
    tolerance_pct: float = SR_TOLERANCE_PCT,
    max_levels: int = SR_MAX_LEVELS
):
    highs = df["High"].values
    lows = df["Low"].values
    n = len(df)
    raw_pivots = []

    for i in range(window, n - window):
        recency_weight = 1.5 if i >= (n - 50) else 1.0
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

    levels = []
    for cluster in clusters:
        touches = len(cluster)
        score = sum(w for _, w in cluster)
        if touches >= 2 or score >= 1.5:
            levels.append({
                "level": round(float(np.mean([p for p, _ in cluster])), 2),
                "touches": touches,
                "score": round(score, 1)
            })

    levels.sort(key=lambda x: x["score"], reverse=True)
    return sorted(levels[:max_levels], key=lambda x: x["level"], reverse=True)


def evaluate_trade_rules(df: pd.DataFrame, sr_levels: list, sma_slope: str) -> dict:
    curr = df.iloc[-1]
    prev = df.iloc[-2]
    recent_10 = df.tail(10)

    close = float(curr["Close"])
    open_p = float(curr["Open"])
    high = float(curr["High"])
    low = float(curr["Low"])
    prev_close = float(prev["Close"])
    sma50 = float(curr["SMA_50"])
    rsi = float(curr["RSI_14"])

    levels = sorted([item["level"] for item in sr_levels])
    supports_below = [lvl for lvl in levels if lvl < close]
    resistances_above = [lvl for lvl in levels if lvl > close]

    nearest_support = supports_below[-1] if supports_below else round(float(recent_10["Low"].min()), 2)
    nearest_resistance = resistances_above[0] if resistances_above else round(float(recent_10["High"].max()), 2)

    signal = "WAIT"
    setup_type = "NONE"
    reason = "No clean breakout or S&R rejection trigger."
    entry = None
    stop_loss = None
    target_1 = None
    target_2 = None
    rr_ratio = None

    # 1. LONG (BUY) EVALUATION
    if close > sma50 and sma_slope in ("RISING", "FLAT") and (48.0 <= rsi <= 75.0):
        broken_res = [
            lvl for lvl in levels
            if prev_close <= lvl and close > lvl * (1 + 0.001) and close > open_p
        ]
        touched_support = (
            abs(low - nearest_support) / nearest_support <= SR_PROXIMITY_PCT
            or abs(low - sma50) / sma50 <= SR_PROXIMITY_PCT
        ) and close > open_p and close > prev_close

        if broken_res:
            brk_lvl = broken_res[-1]
            sl = round(min(float(recent_10["Low"].min()), brk_lvl * (1 - 0.005)), 2)
            risk = close - sl
            if risk > 0:
                t1 = round(close + 2.0 * risk, 2)
                t2 = nearest_resistance if nearest_resistance > t1 else round(close + 3.0 * risk, 2)
                signal = "BUY"
                setup_type = "RESISTANCE_BREAKOUT"
                entry = round(close, 2)
                stop_loss = sl
                target_1 = t1
                target_2 = t2
                rr_ratio = round((t1 - entry) / risk, 2)
                reason = f"H1 closed green above resistance {brk_lvl} with {sma_slope} {SMA_PERIOD} SMA ({round(sma50, 2)}) & RSI {round(rsi, 1)}."

        elif touched_support:
            sl = round(min(low, nearest_support) * (1 - 0.004), 2)
            risk = close - sl
            reward_to_res = nearest_resistance - close
            if risk > 0 and (reward_to_res / risk) >= MIN_RR_RATIO:
                t1 = round(close + 2.0 * risk, 2)
                t2 = nearest_resistance
                signal = "BUY"
                setup_type = "SUPPORT_BOUNCE"
                entry = round(close, 2)
                stop_loss = sl
                target_1 = min(t1, t2)
                target_2 = max(t1, t2)
                rr_ratio = round((target_1 - entry) / risk, 2)
                reason = f"Bullish H1 bounce off support {nearest_support} / {SMA_PERIOD} SMA ({round(sma50, 2)}) with RSI {round(rsi, 1)}."

    # 2. SHORT (SELL) EVALUATION
    elif close < sma50 and sma_slope in ("FALLING", "FLAT") and (25.0 <= rsi <= 52.0):
        broken_sup = [
            lvl for lvl in levels
            if prev_close >= lvl and close < lvl * (1 - 0.001) and close < open_p
        ]
        rejected_ceiling = (
            abs(high - sma50) / sma50 <= SR_PROXIMITY_PCT
            or abs(high - nearest_resistance) / nearest_resistance <= SR_PROXIMITY_PCT
        ) and close < open_p and close < prev_close

        if broken_sup:
            brk_lvl = broken_sup[0]
            sl = round(max(float(recent_10["High"].max()), brk_lvl * (1 + 0.005)), 2)
            risk = sl - close
            if risk > 0:
                t1 = round(close - 2.0 * risk, 2)
                t2 = nearest_support if nearest_support < t1 else round(close - 3.0 * risk, 2)
                signal = "SELL"
                setup_type = "SUPPORT_BREAKDOWN"
                entry = round(close, 2)
                stop_loss = sl
                target_1 = t1
                target_2 = t2
                rr_ratio = round((entry - t1) / risk, 2)
                reason = f"H1 closed red below support {brk_lvl} with {sma_slope} {SMA_PERIOD} SMA ({round(sma50, 2)}) & RSI {round(rsi, 1)}."

        elif rejected_ceiling:
            sl = round(max(high, sma50) * (1 + 0.004), 2)
            risk = sl - close
            reward_to_sup = close - nearest_support
            if risk > 0 and (reward_to_sup / risk) >= MIN_RR_RATIO:
                t1 = round(close - 2.0 * risk, 2)
                t2 = nearest_support
                signal = "SELL"
                setup_type = "SMA_RESISTANCE_REJECTION"
                entry = round(close, 2)
                stop_loss = sl
                target_1 = max(t1, t2)
                target_2 = min(t1, t2)
                rr_ratio = round((entry - target_1) / risk, 2)
                reason = f"Bearish H1 rejection at {SMA_PERIOD} SMA ({round(sma50, 2)}) / resistance {nearest_resistance} with RSI {round(rsi, 1)}."

    if signal == "WAIT":
        if close > sma50 and rsi > 75:
            reason = f"Uptrend above {SMA_PERIOD} SMA ({round(sma50, 2)}), but RSI ({round(rsi, 1)}) is overbought — wait for pullback."
        elif close < sma50 and rsi < 25:
            reason = f"Downtrend below {SMA_PERIOD} SMA ({round(sma50, 2)}), but RSI ({round(rsi, 1)}) is oversold — do not short at bottom."
        elif close < sma50 and abs(close - nearest_support) / nearest_support <= SR_PROXIMITY_PCT:
            reason = f"Below falling {SMA_PERIOD} SMA ({round(sma50, 2)}), sitting directly on support {nearest_support} — wait for breakdown below {nearest_support} or bounce to SMA."
        elif close > sma50:
            reason = f"Above {sma_slope} {SMA_PERIOD} SMA ({round(sma50, 2)}), consolidating mid-range between support {nearest_support} and resistance {nearest_resistance}."
        else:
            reason = f"Below {sma_slope} {SMA_PERIOD} SMA ({round(sma50, 2)}), consolidating mid-range between support {nearest_support} and resistance {nearest_resistance}."

    return {
        "trigger_timestamp_ist": str(df.index[-1]),
        "signal": signal,
        "setup_type": setup_type,
        "entry": entry,
        "stop_loss": stop_loss,
        "target_1": target_1,
        "target_2": target_2,
        "risk_reward": rr_ratio,
        "nearest_support": nearest_support,
        "nearest_resistance": nearest_resistance,
        "reason": reason
    }


def evaluate_live_window_triggers(window_df: pd.DataFrame, live_days: int) -> tuple[dict, list[dict]]:
    """
    Scans every 1H bar across the last `live_days` trading dates in LIVE mode.
    Returns:
      - active_trade_plan: the latest BUY/SELL trigger from the window (or the latest bar's WAIT plan)
      - recent_triggers: all BUY/SELL triggers fired within the last `live_days` trading days
    """
    unique_dates = sorted(pd.Series(window_df.index.date).unique())
    scan_dates = set(unique_dates[-live_days:])
    scan_indices = [i for i, ts in enumerate(window_df.index) if ts.date() in scan_dates and i >= 4]

    recent_triggers = []
    latest_eval = None

    for idx in scan_indices:
        sub_df = window_df.iloc[: idx + 1]
        sub_chart_df = sub_df.tail(CHART_CANDLES)
        sub_sr = detect_support_resistance(sub_chart_df)
        sub_slope = compute_sma_slope(sub_df)
        plan = evaluate_trade_rules(sub_df, sub_sr, sub_slope)
        latest_eval = plan

        if plan["signal"] in ("BUY", "SELL"):
            bar_row = sub_df.iloc[-1]
            recent_triggers.append({
                "timestamp_ist": str(sub_df.index[-1]),
                "close": round(float(bar_row["Close"]), 2),
                "sma_50": round(float(bar_row["SMA_50"]), 2),
                "rsi_14": round(float(bar_row["RSI_14"]), 2),
                **plan
            })

    if latest_eval is None:
        sr_levels = detect_support_resistance(window_df.tail(CHART_CANDLES))
        latest_eval = evaluate_trade_rules(window_df, sr_levels, compute_sma_slope(window_df))

    if recent_triggers:
        latest_trig = recent_triggers[-1]
        active_plan = {k: latest_trig[k] for k in latest_eval.keys()}
        if latest_trig["timestamp_ist"] != str(window_df.index[-1]):
            active_plan["reason"] = f"[{latest_trig['timestamp_ist']}] {active_plan['reason']}"
        return active_plan, recent_triggers

    return latest_eval, []


def process_from_local(symbol: str, groups: list, data_dir: str, out_dir: str, run_cfg: dict) -> dict:
    s_name = safe_name(symbol)

    # Load and merge base + delta CSVs
    df, raw_csv_path, delta_csv_path = load_combined_hourly_df(s_name, data_dir)

    # 1. Optional NSE 15:15 filter (keeps raw files intact, filters in memory)
    if EXCLUDE_NSE_1515 and (symbol.endswith(".NS") or symbol.startswith("^NSE") or symbol.startswith("^CNX")):
        valid_nse_hours = {(9, 15), (10, 15), (11, 15), (12, 15), (13, 15), (14, 15)}
        df = df[[(ts.hour, ts.minute) in valid_nse_hours for ts in df.index]]

    # 2. Point-in-time cutoff ONLY in BACKTEST mode (LIVE mode uses latest available bar)
    if run_cfg["mode"] == "BACKTEST" and (run_cfg["backtest_last_date"] or run_cfg["backtest_last_time"]):
        target_date_str = (
            str(run_cfg["backtest_last_date"]).strip()
            if run_cfg["backtest_last_date"]
            else df.index[-1].strftime("%Y-%m-%d")
        )
        target_time_str = (
            str(run_cfg["backtest_last_time"]).strip()
            if run_cfg["backtest_last_time"]
            else "23:59"
        )

        cutoff_ts = pd.Timestamp(f"{target_date_str} {target_time_str}")
        if df.index.tz is not None and cutoff_ts.tz is None:
            cutoff_ts = cutoff_ts.tz_localize(df.index.tz)

        df = df[df.index <= cutoff_ts]

        if df.empty:
            raise ValueError(f"No data available at or before {cutoff_ts}")

    if len(df) < SMA_PERIOD + 5:
        raise ValueError(f"Insufficient rows ({len(df)}) before slicing to compute {SMA_PERIOD} SMA")

    # 3. Compute indicators on full available history BEFORE slicing to LOOKBACK_MONTHS
    df["SMA_50"] = df["Close"].rolling(window=SMA_PERIOD).mean()
    df["RSI_14"] = compute_rsi(df["Close"], period=RSI_PERIOD)
    df.dropna(subset=["SMA_50"], inplace=True)

    # 4. Slice to the last `LOOKBACK_MONTHS`
    end_ts = df.index[-1]
    start_ts = end_ts - pd.DateOffset(months=LOOKBACK_MONTHS)
    window_df = df[df.index >= start_ts].copy()

    if len(window_df) < 15:
        raise ValueError(f"Only {len(window_df)} rows in the last {LOOKBACK_MONTHS} month(s)")

    chart_df = window_df.tail(CHART_CANDLES).copy()
    sr_levels = detect_support_resistance(chart_df)
    latest = window_df.iloc[-1]
    sma_slope = compute_sma_slope(window_df)

    # 5. Evaluate trade rules:
    #    - LIVE mode scans all 1H candles across the last `live_trigger_days` trading days
    #    - BACKTEST mode evaluates strictly the final bar at the point-in-time cutoff
    if run_cfg["mode"] == "LIVE":
        trade_plan, recent_triggers = evaluate_live_window_triggers(
            window_df, run_cfg["live_trigger_days"]
        )
    else:
        trade_plan = evaluate_trade_rules(window_df, sr_levels, sma_slope)
        recent_triggers = (
            [{
                "timestamp_ist": str(window_df.index[-1]),
                "close": round(float(latest["Close"]), 2),
                "sma_50": round(float(latest["SMA_50"]), 2),
                "rsi_14": round(float(latest["RSI_14"]), 2),
                **trade_plan
            }]
            if trade_plan["signal"] in ("BUY", "SELL")
            else []
        )

    # Save Processed Hourly CSV
    out_csv_filename = f"{s_name}_hourly.csv"
    out_csv_path = os.path.join(out_dir, out_csv_filename)
    window_df.tail(EXPORT_CSV_ROWS).round(2).to_csv(out_csv_path)

    # Save Candlestick Chart PNG
    png_filename = f"{s_name}_chart.png"
    png_path = os.path.join(out_dir, png_filename)
    add_plots = [
        mpf.make_addplot(chart_df["SMA_50"], color="#2962FF", width=1.4, label=f"{SMA_PERIOD} SMA"),
        mpf.make_addplot(chart_df["RSI_14"], panel=1, color="#7E57C2", width=1.2, ylabel=f"RSI ({RSI_PERIOD})"),
        mpf.make_addplot([70] * len(chart_df), panel=1, color="#B0BEC5", linestyle="--", width=0.8),
        mpf.make_addplot([30] * len(chart_df), panel=1, color="#B0BEC5", linestyle="--", width=0.8),
    ]

    hlines_dict = dict(
        hlines=[item["level"] for item in sr_levels],
        colors=["#6A1B9A"] * len(sr_levels),
        linestyle="-.",
        linewidths=1.0,
        alpha=0.85
    ) if sr_levels else None

    mc = mpf.make_marketcolors(up="#089981", down="#F23645", edge="inherit", wick="inherit")
    style = mpf.make_mpf_style(
        base_mpf_style="charles",
        marketcolors=mc,
        gridstyle=":",
        gridcolor="#E0E3EB",
        facecolor="white"
    )

    mode_tag = (
        f"LIVE {run_cfg['live_trigger_days']}D"
        if run_cfg["mode"] == "LIVE"
        else "BACKTEST"
    )
    plot_kwargs = dict(
        type="candle",
        style=style,
        title=f"\n{symbol} [{trade_plan['signal']}] | {mode_tag} 1H ({LOOKBACK_MONTHS}M) | {SMA_PERIOD} SMA + Auto S&R",
        ylabel="Price",
        volume=False,
        addplot=add_plots,
        panel_ratios=(3, 1),
        figratio=(16, 9),
        figscale=1.2,
        datetime_format="%d %b %H:%M",
        xrotation=15,
        savefig=dict(fname=png_path, dpi=150, bbox_inches="tight")
    )
    if hlines_dict:
        plot_kwargs["hlines"] = hlines_dict

    mpf.plot(chart_df, **plot_kwargs)

    # Save Per-Symbol State JSON
    current_price = round(float(latest["Close"]), 2)
    sma_val = round(float(latest["SMA_50"]), 2)
    json_filename = f"{s_name}_state.json"
    json_path = os.path.join(out_dir, json_filename)

    state_payload = {
        "mode": run_cfg["mode"],
        "live_trigger_days": run_cfg["live_trigger_days"],
        "symbol": symbol,
        "safe_symbol": s_name,
        "groups": groups,
        "timeframe": "1h",
        "window_range": {
            "start_ist": str(window_df.index[0]),
            "end_ist": str(window_df.index[-1]),
            "candles_in_window": len(window_df)
        },
        "latest_candle": {
            "timestamp_ist": str(window_df.index[-1]),
            "open": round(float(latest["Open"]), 2),
            "high": round(float(latest["High"]), 2),
            "low": round(float(latest["Low"]), 2),
            "close": current_price,
            "sma_50": sma_val,
            "sma_50_slope": sma_slope,
            "price_vs_sma50": "ABOVE" if current_price > sma_val else "BELOW",
            "rsi_14": round(float(latest["RSI_14"]), 2)
        },
        "trade_plan": trade_plan,
        "recent_triggers": recent_triggers,
        "detected_sr_levels": sr_levels,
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


def generate_html_dashboard(states: list, out_dir: str, generated_at: str, run_cfg: dict) -> str:
    signal_priority = {"BUY": 0, "SELL": 1, "WAIT": 2}
    ordered_states = sorted(
        states,
        key=lambda s: (signal_priority.get(s["trade_plan"]["signal"], 9), s["symbol"])
    )

    shortlisted = [s for s in ordered_states if s["trade_plan"]["signal"] in ("BUY", "SELL")]

    if shortlisted:
        shortlist_items = []
        for s in shortlisted:
            sig = s["trade_plan"]["signal"]
            badge_cls = "badge-buy" if sig == "BUY" else "badge-sell"
            sym_esc = html.escape(s["symbol"])
            anchor = html.escape(s["safe_symbol"])
            entry = s["trade_plan"]["entry"]
            t1 = s["trade_plan"]["target_1"]
            trig_ts = s["trade_plan"].get("trigger_timestamp_ist", "")
            trig_time_short = trig_ts[5:16] if len(trig_ts) >= 16 else trig_ts
            trig_count = len(s.get("recent_triggers", []))
            count_tag = f" &bull; {trig_count}x" if trig_count > 1 else ""
            shortlist_items.append(
                f'<a class="pill-link {badge_cls}" href="#card-{anchor}">'
                f'<strong>{sym_esc}</strong> &bull; {sig} @ {entry} (T1: {t1} | {html.escape(trig_time_short)}{count_tag})</a>'
            )
        shortlist_html = "\n".join(shortlist_items)
    else:
        window_note = (
            f"across the last {run_cfg['live_trigger_days']} trading day(s)"
            if run_cfg["mode"] == "LIVE"
            else "on the final candle of this window"
        )
        shortlist_html = f'<span class="muted">No active BUY or SELL setups triggered {html.escape(window_note)}.</span>'

    all_links = []
    for s in ordered_states:
        sig = s["trade_plan"]["signal"]
        badge_cls = "pill-buy" if sig == "BUY" else ("pill-sell" if sig == "SELL" else "pill-wait")
        sym_esc = html.escape(s["symbol"])
        anchor = html.escape(s["safe_symbol"])
        all_links.append(
            f'<a class="pill-link {badge_cls}" href="#card-{anchor}">{sym_esc} [{sig}]</a>'
        )
    all_links_html = "\n".join(all_links)

    cards_html = []
    for s in ordered_states:
        sym_esc = html.escape(s["symbol"])
        anchor = html.escape(s["safe_symbol"])
        groups_esc = html.escape(", ".join(s["groups"]))
        lc = s["latest_candle"]
        tp = s["trade_plan"]
        sig = tp["signal"]

        card_border = "card-buy" if sig == "BUY" else ("card-sell" if sig == "SELL" else "card-wait")
        sig_badge = "badge-buy" if sig == "BUY" else ("badge-sell" if sig == "SELL" else "badge-wait")
        png_rel = html.escape(s["artifacts"]["chart_png_filename"])
        csv_rel = html.escape(s["artifacts"]["csv_filename"])

        sr_text = ", ".join(
            f"{lvl['level']} ({lvl['touches']}t)" for lvl in s["detected_sr_levels"]
        ) or "None"

        entry_str = str(tp["entry"]) if tp["entry"] is not None else "—"
        sl_str = str(tp["stop_loss"]) if tp["stop_loss"] is not None else "—"
        t1_str = str(tp["target_1"]) if tp["target_1"] is not None else "—"
        t2_str = str(tp["target_2"]) if tp["target_2"] is not None else "—"
        rr_str = f"1:{tp['risk_reward']}" if tp["risk_reward"] is not None else "—"
        trig_ts_str = html.escape(tp.get("trigger_timestamp_ist") or lc["timestamp_ist"])

        recent_trigs = s.get("recent_triggers", [])
        if recent_trigs:
            trig_rows = []
            for rt in recent_trigs:
                trig_rows.append(
                    f"<li><strong>{html.escape(rt['timestamp_ist'])}</strong> &mdash; "
                    f"<strong>{html.escape(rt['signal'])}</strong> ({html.escape(rt['setup_type'])}) "
                    f"@ {rt['entry']} | SL: {rt['stop_loss']} | T1: {rt['target_1']} | R:R 1:{rt['risk_reward']}</li>"
                )
            trig_history_html = (
                f'<div class="trig-history"><strong>Triggered Bars in Last {run_cfg["live_trigger_days"]} Day(s):</strong>'
                f'<ul>{"".join(trig_rows)}</ul></div>'
            )
        else:
            trig_history_html = ""

        cards_html.append(f"""
        <section class="card {card_border}" id="card-{anchor}">
          <div class="card-header">
            <div>
              <h2>{sym_esc} <span class="group-tag">{groups_esc}</span></h2>
              <div class="sub-meta">Last Bar: {html.escape(lc['timestamp_ist'])} &bull; Trigger Bar: {trig_ts_str} &bull; Window: {s['window_range']['candles_in_window']} bars &bull; <a href="{png_rel}" target="_blank">Open PNG</a> &bull; <a href="{csv_rel}" target="_blank">Download CSV</a></div>
            </div>
            <div class="header-right">
              <span class="signal-badge {sig_badge}">{sig}</span>
              <a class="top-link" href="#top">&uarr; Top</a>
            </div>
          </div>

          <div class="chart-wrap">
            <img src="{png_rel}" alt="{sym_esc} 1H Chart" loading="lazy">
          </div>

          <div class="analysis-box">
            <div class="reason-banner"><strong>Analysis:</strong> {html.escape(tp['reason'])}</div>
            {trig_history_html}
            <table class="metrics-table">
              <tr>
                <th>Last Close</th><td><strong>{lc['close']}</strong> ({lc['price_vs_sma50']} {SMA_PERIOD} SMA)</td>
                <th>{SMA_PERIOD} SMA</th><td>{lc['sma_50']} ({lc['sma_50_slope']})</td>
                <th>RSI ({RSI_PERIOD})</th><td>{lc['rsi_14']}</td>
              </tr>
              <tr>
                <th>Setup Type</th><td>{html.escape(tp['setup_type'])}</td>
                <th>Nearest Support</th><td>{tp['nearest_support']}</td>
                <th>Nearest Resistance</th><td>{tp['nearest_resistance']}</td>
              </tr>
              <tr>
                <th>Entry</th><td><strong>{entry_str}</strong></td>
                <th>Stop-Loss</th><td><strong>{sl_str}</strong></td>
                <th>Targets (R:R)</th><td>T1: <strong>{t1_str}</strong> | T2: {t2_str} ({rr_str})</td>
              </tr>
              <tr>
                <th>All S&amp;R Zones</th><td colspan="5">{html.escape(sr_text)}</td>
              </tr>
            </table>
          </div>
        </section>
        """)

    cutoff_label = (
        f"Last {run_cfg['live_trigger_days']} Trading Day(s) (LIVE)"
        if run_cfg["mode"] == "LIVE"
        else f"{run_cfg.get('backtest_last_date') or 'Latest'} {run_cfg.get('backtest_last_time') or ''}".strip()
    )
    cfg_summary = (
        f"Mode: {run_cfg['mode']} | Trigger Window: {cutoff_label} | Lookback: {run_cfg['lookback_months']}M | "
        f"Delta: {run_cfg['use_delta_data']} | Exclude 15:15: {run_cfg['exclude_nse_1515']} | "
        f"SMA: {run_cfg['sma_period']} | RSI: {run_cfg['rsi_period']} | "
        f"Min R:R: 1:{run_cfg['min_rr_ratio']} | Out: {run_cfg['output_dir']}"
    )
    mode_badge_cls = "mode-live" if run_cfg["mode"] == "LIVE" else "mode-bt"

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>[{html.escape(run_cfg['mode'])}] 1H Trading Dashboard ({html.escape(run_cfg['output_dir'])})</title>
  <style>
    :root {{
      --bg: #f4f6f9;
      --card: #ffffff;
      --text: #1e293b;
      --muted: #64748b;
      --border: #e2e8f0;
      --buy: #089981;
      --buy-bg: #e6f7f4;
      --sell: #f23645;
      --sell-bg: #fdebec;
      --wait: #475569;
      --wait-bg: #f1f5f9;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif;
      background: var(--bg);
      color: var(--text);
      margin: 0;
      padding: 12px;
      line-height: 1.45;
    }}
    .container {{ max-width: 1150px; margin: 0 auto; }}
    .nav-panel {{
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 16px;
      margin-bottom: 20px;
      box-shadow: 0 1px 3px rgba(0,0,0,0.05);
    }}
    .nav-panel h1 {{ margin: 0 0 4px 0; font-size: 1.3rem; display: flex; align-items: center; gap: 10px; }}
    .mode-pill {{
      font-size: 0.78rem;
      font-weight: 700;
      padding: 3px 10px;
      border-radius: 999px;
      letter-spacing: 0.04em;
    }}
    .mode-live {{ background: #dcfce7; color: #166534; border: 1px solid #86efac; }}
    .mode-bt {{ background: #fef3c7; color: #92400e; border: 1px solid #fcd34d; }}
    .timestamp {{ color: var(--muted); font-size: 0.85rem; margin-bottom: 4px; }}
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
      font-size: 0.82rem;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: var(--muted);
      margin-bottom: 8px;
    }}
    .pill-wrap {{ display: flex; flex-wrap: wrap; gap: 6px; }}
    .pill-link {{
      text-decoration: none;
      font-size: 0.82rem;
      padding: 5px 10px;
      border-radius: 6px;
      border: 1px solid var(--border);
      color: var(--text);
      background: #fff;
      display: inline-block;
    }}
    .pill-link:hover {{ opacity: 0.85; }}
    .pill-buy, .badge-buy {{ background: var(--buy-bg); color: var(--buy); border-color: #99e2d5; }}
    .pill-sell, .badge-sell {{ background: var(--sell-bg); color: var(--sell); border-color: #f9b4ba; }}
    .pill-wait, .badge-wait {{ background: var(--wait-bg); color: var(--wait); }}
    .card {{
      background: var(--card);
      border: 1px solid var(--border);
      border-left: 5px solid var(--border);
      border-radius: 10px;
      padding: 16px;
      margin-bottom: 22px;
      box-shadow: 0 1px 3px rgba(0,0,0,0.05);
    }}
    .card-buy {{ border-left-color: var(--buy); }}
    .card-sell {{ border-left-color: var(--sell); }}
    .card-header {{
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      flex-wrap: wrap;
      gap: 8px;
      margin-bottom: 12px;
    }}
    .card-header h2 {{ margin: 0; font-size: 1.15rem; }}
    .group-tag {{
      font-size: 0.75rem;
      font-weight: 600;
      background: #e2e8f0;
      color: #334155;
      padding: 2px 7px;
      border-radius: 4px;
      vertical-align: middle;
    }}
    .sub-meta {{ font-size: 0.8rem; color: var(--muted); margin-top: 3px; }}
    .sub-meta a {{ color: #2563eb; text-decoration: none; }}
    .header-right {{ display: flex; align-items: center; gap: 10px; }}
    .signal-badge {{
      font-weight: 700;
      font-size: 0.85rem;
      padding: 4px 12px;
      border-radius: 999px;
      border: 1px solid transparent;
    }}
    .top-link {{ font-size: 0.8rem; color: var(--muted); text-decoration: none; }}
    .chart-wrap img {{
      width: 100%;
      height: auto;
      border: 1px solid var(--border);
      border-radius: 6px;
      display: block;
    }}
    .analysis-box {{ margin-top: 12px; }}
    .reason-banner {{
      background: #f8fafc;
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 9px 12px;
      font-size: 0.9rem;
      margin-bottom: 10px;
    }}
    .trig-history {{
      background: #fffbeb;
      border: 1px solid #fde68a;
      border-radius: 6px;
      padding: 8px 12px;
      font-size: 0.84rem;
      margin-bottom: 10px;
      color: #78350f;
    }}
    .trig-history ul {{ margin: 4px 0 0 18px; padding: 0; }}
    .metrics-table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 0.84rem;
    }}
    .metrics-table th, .metrics-table td {{
      border: 1px solid var(--border);
      padding: 6px 9px;
      text-align: left;
    }}
    .metrics-table th {{
      background: #f8fafc;
      color: var(--muted);
      font-weight: 600;
      width: 13%;
    }}
    @media (max-width: 720px) {{
      .metrics-table, .metrics-table tbody, .metrics-table tr, .metrics-table th, .metrics-table td {{
        display: block;
        width: 100%;
      }}
      .metrics-table th {{ border-bottom: none; padding-bottom: 2px; }}
      .metrics-table td {{ border-top: none; padding-top: 2px; margin-bottom: 4px; }}
    }}
  </style>
</head>
<body id="top">
  <div class="container">
    <div class="nav-panel">
      <h1>1H Multi-Symbol Trading Dashboard <span class="mode-pill {mode_badge_cls}">{html.escape(run_cfg['mode'])} MODE</span></h1>
      <div class="timestamp">Generated at: {html.escape(generated_at)} &bull; Total Symbols: {len(ordered_states)} &bull; Shortlisted Symbols: {len(shortlisted)}</div>
      <div class="cfg-bar">{html.escape(cfg_summary)}</div>

      <div class="nav-section">
        <div class="nav-title">Shortlisted Trade Triggers (BUY / SELL)</div>
        <div class="pill-wrap">
          {shortlist_html}
        </div>
      </div>

      <div class="nav-section">
        <div class="nav-title">All Symbol Charts &amp; Analysis ({len(ordered_states)})</div>
        <div class="pill-wrap">
          {all_links_html}
        </div>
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


def run_processing(mode_override: str | None = None, live_days_override: int | None = None):
    base_dir = os.path.dirname(os.path.abspath(__file__))
    config_path = os.path.join(base_dir, CONFIG_FILE)

    run_cfg = resolve_runtime_settings(mode_override, live_days_override)
    data_dir = os.path.join(base_dir, run_cfg["data_dir"])
    out_dir = os.path.join(base_dir, run_cfg["output_dir"])
    os.makedirs(out_dir, exist_ok=True)

    active_groups, symbols, symbol_to_groups = load_active_symbols(config_path)
    window_desc = (
        f"last {run_cfg['live_trigger_days']} trading day(s)"
        if run_cfg["mode"] == "LIVE"
        else f"cutoff {run_cfg['backtest_last_date']} {run_cfg['backtest_last_time']}"
    )
    print(
        f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] "
        f"[{run_cfg['mode']}] Running {LOOKBACK_MONTHS}M lookback ({window_desc}) on {len(symbols)} symbols -> '{run_cfg['output_dir']}\\'..."
    )

    processed_at = datetime.now().astimezone().isoformat()
    manifest = {
        "mode": run_cfg["mode"],
        "processed_at_ist": processed_at,
        "parameters": run_cfg,
        "active_groups": active_groups,
        "total_symbols": len(symbols),
        "actionable_count": 0,
        "succeeded": [],
        "failed": []
    }

    actionable_signals = []

    for symbol in symbols:
        try:
            state = process_from_local(symbol, symbol_to_groups[symbol], data_dir, out_dir, run_cfg)
            manifest["succeeded"].append(state)
            for trig in state.get("recent_triggers", []):
                actionable_signals.append({
                    "mode": run_cfg["mode"],
                    "symbol": state["symbol"],
                    "groups": state["groups"],
                    "latest_close": state["latest_candle"]["close"],
                    **trig
                })
        except Exception as exc:
            manifest["failed"].append({"symbol": symbol, "error": str(exc)})
            print(f"  [ERROR] {symbol}: {exc}")

    manifest["actionable_count"] = len(actionable_signals)

    with open(os.path.join(out_dir, "master_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    signals_path = os.path.join(out_dir, "trade_signals.json")
    with open(signals_path, "w", encoding="utf-8") as f:
        json.dump({
            "mode": run_cfg["mode"],
            "generated_at_ist": processed_at,
            "parameters": run_cfg,
            "actionable_count": len(actionable_signals),
            "signals": actionable_signals
        }, f, indent=2)

    html_path = generate_html_dashboard(manifest["succeeded"], out_dir, processed_at, run_cfg)

    print("\n" + "=" * 112)
    print(f"[{run_cfg['mode']}] ACTIONABLE TRADE SIGNALS ({len(actionable_signals)} triggers across {window_desc} | Output: {run_cfg['output_dir']})")
    print("=" * 112)
    if actionable_signals:
        print(f"{'TRIGGER BAR (IST)':<20} {'SYMBOL':<14} {'SIGNAL':<6} {'SETUP':<24} {'ENTRY':>9} {'SL':>9} {'TARGET 1':>9} {'R:R':>5}")
        print("-" * 112)
        for s in actionable_signals:
            ts_short = s["timestamp_ist"][:19]
            print(f"{ts_short:<20} {s['symbol']:<14} {s['signal']:<6} {s['setup_type']:<24} {s['entry']:>9} {s['stop_loss']:>9} {s['target_1']:>9} {s['risk_reward']:>5}")
    else:
        print(f"No BUY or SELL triggers fired across {window_desc}.")
    print("=" * 112)
    print(f"HTML Dashboard : {html_path}")
    print(f"JSON Shortlist : {signals_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="1H Strategy Scanner (LIVE or BACKTEST mode)")
    parser.add_argument(
        "--mode",
        choices=["live", "backtest", "LIVE", "BACKTEST"],
        default=None,
        help="Override RUN_MODE from config ('live' or 'backtest')"
    )
    parser.add_argument(
        "--days",
        type=int,
        default=None,
        help="Override LIVE_TRIGGER_DAYS (number of recent trading days to scan in LIVE mode)"
    )
    args = parser.parse_args()
    run_processing(mode_override=args.mode, live_days_override=args.days)