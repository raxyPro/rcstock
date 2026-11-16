import os
import sys
import json
import html
import argparse
from datetime import datetime
import numpy as np
import pandas as pd

# ==============================================================================
# 1-YEAR HOURLY SUITABILITY SCANNER CONFIGURATION
# ==============================================================================
CONFIG_FILE = "symbols_config.json"
DATA_DIR = os.path.join("data", "hour")
OUTPUT_DIR = "scan_results"
HTML_FILENAME = "suitability_dashboard.html"
JSON_FILENAME = "suitability_report.json"
TRADES_CSV_FILENAME = "suitability_trade.csv"

# Lookback & Session Filter (Matches hour.py)
SCAN_LOOKBACK_MONTHS = 12                # Full 1-year evaluation window
EXCLUDE_NSE_1515 = True                  # Keep only 09:15 to 14:15 full 1H bars for NSE

# Strategy Parameters (Matches hour.py)
SMA_PERIOD = 50
RSI_PERIOD = 14
SR_LOOKBACK_BARS = 160                   # Rolling window used to compute S&R at each bar
SR_WINDOW = 3
SR_TOLERANCE_PCT = 0.003
SR_MAX_LEVELS = 6
SR_PROXIMITY_PCT = 0.004
MIN_RR_RATIO = 1.5
MAX_HOLD_BARS = 30                       # Max 1H bars (~5 trading days) before closing stale trade

# Suitability Thresholds
MIN_TRADES_FOR_RELIABILITY = 8           # Minimum 1H setups in 1 year to be considered active
MIN_PROFIT_FACTOR = 1.25                 # Minimum Profit Factor for "SUITABLE" verdict
MIN_WIN_RATE_PCT = 40.0                  # Minimum Win Rate % (given ~1:2 R:R)
# ==============================================================================


def safe_name(symbol: str) -> str:
    return symbol.replace("=", "_").replace("^", "").replace(".", "_").replace("&", "_")


def load_active_symbols(config_path: str):
    if not os.path.exists(config_path):
        raise FileNotFoundError(f"Configuration file not found: {config_path}")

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


def compute_rsi(series: pd.Series, period: int = 14) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def compute_atr_pct(df: pd.DataFrame, period: int = 14) -> pd.Series:
    prev_close = df["Close"].shift(1)
    tr = pd.concat([
        df["High"] - df["Low"],
        (df["High"] - prev_close).abs(),
        (df["Low"] - prev_close).abs()
    ], axis=1).max(axis=1)
    atr = tr.rolling(window=period).mean()
    return (atr / df["Close"]) * 100.0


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


def evaluate_signal_at_bar(slice_df: pd.DataFrame, sr_levels: list, sma_slope: str) -> dict:
    """Exact replica of hour.py rule engine evaluated at the last candle of slice_df."""
    curr = slice_df.iloc[-1]
    prev = slice_df.iloc[-2]
    recent_10 = slice_df.tail(10)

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
                return {
                    "signal": "BUY",
                    "setup_type": "RESISTANCE_BREAKOUT",
                    "entry": round(close, 2),
                    "stop_loss": sl,
                    "target_1": t1,
                    "risk": risk,
                    "sma_50": round(sma50, 2),
                    "rsi_14": round(rsi, 2)
                }

        elif touched_support:
            sl = round(min(low, nearest_support) * (1 - 0.004), 2)
            risk = close - sl
            reward_to_res = nearest_resistance - close
            if risk > 0 and (reward_to_res / risk) >= MIN_RR_RATIO:
                t1 = min(round(close + 2.0 * risk, 2), nearest_resistance)
                return {
                    "signal": "BUY",
                    "setup_type": "SUPPORT_BOUNCE",
                    "entry": round(close, 2),
                    "stop_loss": sl,
                    "target_1": t1,
                    "risk": risk,
                    "sma_50": round(sma50, 2),
                    "rsi_14": round(rsi, 2)
                }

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
                return {
                    "signal": "SELL",
                    "setup_type": "SUPPORT_BREAKDOWN",
                    "entry": round(close, 2),
                    "stop_loss": sl,
                    "target_1": t1,
                    "risk": risk,
                    "sma_50": round(sma50, 2),
                    "rsi_14": round(rsi, 2)
                }

        elif rejected_ceiling:
            sl = round(max(high, sma50) * (1 + 0.004), 2)
            risk = sl - close
            reward_to_sup = close - nearest_support
            if risk > 0 and (reward_to_sup / risk) >= MIN_RR_RATIO:
                t1 = max(round(close - 2.0 * risk, 2), nearest_support)
                return {
                    "signal": "SELL",
                    "setup_type": "SMA_RESISTANCE_REJECTION",
                    "entry": round(close, 2),
                    "stop_loss": sl,
                    "target_1": t1,
                    "risk": risk,
                    "sma_50": round(sma50, 2),
                    "rsi_14": round(rsi, 2)
                }

    return {"signal": "WAIT"}


def score_suitability(metrics: dict) -> tuple:
    """Computes a 0-100 suitability score, grade (A/B/C/D), and plain-English verdict."""
    trades = metrics["total_trades"]
    win_rate = metrics["win_rate_pct"]
    pf = metrics["profit_factor"]
    net_ret = metrics["net_return_pct"]
    atr_pct = metrics["avg_atr_pct"]
    expectancy_r = metrics["expectancy_r"]

    if trades < 4:
        return 15, "D", "UNSUITABLE (Too few clean 1H setups in 12 months)"

    # 1. Profit Factor Score (0 - 35 pts)
    pf_capped = min(pf, 3.0)
    pf_score = max(0.0, ((pf_capped - 0.8) / 2.2) * 35.0)

    # 2. Win Rate Score (0 - 25 pts)
    wr_score = min(25.0, max(0.0, ((win_rate - 25.0) / 40.0) * 25.0))

    # 3. Net Return Score (0 - 20 pts)
    ret_score = min(20.0, max(0.0, ((net_ret + 5.0) / 35.0) * 20.0))

    # 4. Trade Frequency Score (0 - 10 pts)
    freq_score = min(10.0, (trades / 20.0) * 10.0)

    # 5. Hourly Volatility / ATR% Score (0 - 10 pts)
    if atr_pct < 0.25:
        vol_score = 2.0
    elif atr_pct <= 1.8:
        vol_score = 10.0
    else:
        vol_score = 6.0

    total_score = round(pf_score + wr_score + ret_score + freq_score + vol_score, 1)

    if total_score >= 72 and pf >= 1.4 and trades >= MIN_TRADES_FOR_RELIABILITY:
        grade = "A"
        verdict = "HIGHLY SUITABLE"
    elif total_score >= 55 and pf >= MIN_PROFIT_FACTOR and trades >= MIN_TRADES_FOR_RELIABILITY:
        grade = "B"
        verdict = "SUITABLE"
    elif total_score >= 42 and pf >= 1.0:
        grade = "C"
        verdict = "MARGINAL / SELECTIVE"
    else:
        grade = "D"
        verdict = "NOT SUITABLE"

    reasons = []
    if pf < 1.0:
        reasons.append(f"negative edge (PF {pf})")
    elif pf >= 1.5:
        reasons.append(f"strong edge (PF {pf})")
    if trades < MIN_TRADES_FOR_RELIABILITY:
        reasons.append(f"low frequency ({trades} trades)")
    if atr_pct < 0.30:
        reasons.append(f"sluggish 1H range (ATR {atr_pct}%)")
    if expectancy_r > 0.25:
        reasons.append(f"high +{expectancy_r}R expectancy")

    detail = f"{verdict}" + (f" — {', '.join(reasons)}" if reasons else "")
    return total_score, grade, detail


def analyze_symbol_1y(symbol: str, groups: list, data_dir: str) -> tuple:
    """Returns (metrics_dict, list_of_all_trade_dicts)."""
    s_name = safe_name(symbol)
    raw_csv_path = os.path.join(data_dir, f"{s_name}.csv")

    if not os.path.exists(raw_csv_path):
        raise FileNotFoundError(f"Missing CSV file: {raw_csv_path}")

    df = pd.read_csv(raw_csv_path, index_col="Timestamp_IST", parse_dates=True)
    df.sort_index(inplace=True)
    df.dropna(subset=["Open", "High", "Low", "Close"], inplace=True)

    # Apply same NSE 15:15 bar filter as hour.py
    if EXCLUDE_NSE_1515 and (symbol.endswith(".NS") or symbol.startswith("^NSE") or symbol.startswith("^CNX")):
        valid_nse_hours = {(9, 15), (10, 15), (11, 15), (12, 15), (13, 15), (14, 15)}
        df = df[[(ts.hour, ts.minute) in valid_nse_hours for ts in df.index]]

    if len(df) < SMA_PERIOD + 50:
        raise ValueError(f"Insufficient hourly rows ({len(df)}) for 1-year analysis.")

    # Compute indicators on full available history before slicing to 12 months
    df["SMA_50"] = df["Close"].rolling(window=SMA_PERIOD).mean()
    df["RSI_14"] = compute_rsi(df["Close"], period=RSI_PERIOD)
    df["ATR_PCT"] = compute_atr_pct(df, period=14)
    df.dropna(subset=["SMA_50", "RSI_14"], inplace=True)

    # Slice to last 12 months
    end_ts = df.index[-1]
    start_ts = end_ts - pd.DateOffset(months=SCAN_LOOKBACK_MONTHS)
    df_1y = df[df.index >= start_ts].copy()

    if len(df_1y) < SR_LOOKBACK_BARS + 20:
        raise ValueError(f"Only {len(df_1y)} rows in last {SCAN_LOOKBACK_MONTHS}M; need at least {SR_LOOKBACK_BARS + 20}.")

    # Walk-forward simulation across the 1-year window
    trades = []
    active_trade = None
    sr_cache = []
    group_str = ", ".join(groups) if groups else ""

    for i in range(SR_LOOKBACK_BARS, len(df_1y)):
        bar = df_1y.iloc[i]
        bar_ts = df_1y.index[i]
        bar_high = float(bar["High"])
        bar_low = float(bar["Low"])
        bar_close = float(bar["Close"])

        # 1. Manage open position first
        if active_trade is not None:
            active_trade["bars_held"] += 1
            exit_price = None
            outcome = None

            if active_trade["signal"] == "BUY":
                if bar_low <= active_trade["stop_loss"]:
                    exit_price = active_trade["stop_loss"]
                    outcome = "LOSS"
                elif bar_high >= active_trade["target_1"]:
                    exit_price = active_trade["target_1"]
                    outcome = "WIN"
                elif active_trade["bars_held"] >= MAX_HOLD_BARS:
                    exit_price = bar_close
                    outcome = "TIME_EXIT"

            elif active_trade["signal"] == "SELL":
                if bar_high >= active_trade["stop_loss"]:
                    exit_price = active_trade["stop_loss"]
                    outcome = "LOSS"
                elif bar_low <= active_trade["target_1"]:
                    exit_price = active_trade["target_1"]
                    outcome = "WIN"
                elif active_trade["bars_held"] >= MAX_HOLD_BARS:
                    exit_price = bar_close
                    outcome = "TIME_EXIT"

            if exit_price is not None:
                entry = active_trade["entry"]
                risk = active_trade["risk"]
                pnl_pts = (exit_price - entry) if active_trade["signal"] == "BUY" else (entry - exit_price)
                pnl_pct = (pnl_pts / entry) * 100.0
                r_mult = pnl_pts / risk if risk > 0 else 0.0

                trades.append({
                    "symbol": symbol,
                    "groups": group_str,
                    "signal": active_trade["signal"],
                    "setup_type": active_trade["setup_type"],
                    "entry_time": str(active_trade["entry_time"]),
                    "exit_time": str(bar_ts),
                    "entry": entry,
                    "stop_loss": active_trade["stop_loss"],
                    "target_1": active_trade["target_1"],
                    "exit": round(exit_price, 2),
                    "outcome": outcome,
                    "pnl_pts": round(pnl_pts, 2),
                    "pnl_pct": round(pnl_pct, 2),
                    "r_multiple": round(r_mult, 2),
                    "bars_held": active_trade["bars_held"],
                    "entry_sma50": active_trade["entry_sma50"],
                    "entry_rsi14": active_trade["entry_rsi14"]
                })
                active_trade = None
            continue

        # 2. Evaluate new setup when flat
        slice_df = df_1y.iloc[i - SR_LOOKBACK_BARS : i + 1]
        if i == SR_LOOKBACK_BARS or (i % 3 == 0):
            sr_cache = detect_support_resistance(slice_df)

        curr_sma = float(slice_df["SMA_50"].iloc[-1])
        prev_sma = float(slice_df["SMA_50"].iloc[-4])
        pct_slope = ((curr_sma - prev_sma) / prev_sma) * 100.0
        sma_slope = "RISING" if pct_slope > 0.03 else ("FALLING" if pct_slope < -0.03 else "FLAT")

        setup = evaluate_signal_at_bar(slice_df, sr_cache, sma_slope)
        if setup["signal"] in ("BUY", "SELL"):
            active_trade = {
                "signal": setup["signal"],
                "setup_type": setup["setup_type"],
                "entry_time": bar_ts,
                "entry": setup["entry"],
                "stop_loss": setup["stop_loss"],
                "target_1": setup["target_1"],
                "risk": setup["risk"],
                "entry_sma50": setup["sma_50"],
                "entry_rsi14": setup["rsi_14"],
                "bars_held": 0
            }

    # Record any trade still open at the end of the 1-year window as OPEN
    if active_trade is not None:
        last_bar = df_1y.iloc[-1]
        last_close = float(last_bar["Close"])
        entry = active_trade["entry"]
        risk = active_trade["risk"]
        unrealized_pts = (last_close - entry) if active_trade["signal"] == "BUY" else (entry - last_close)
        unrealized_pct = (unrealized_pts / entry) * 100.0
        unrealized_r = unrealized_pts / risk if risk > 0 else 0.0

        trades.append({
            "symbol": symbol,
            "groups": group_str,
            "signal": active_trade["signal"],
            "setup_type": active_trade["setup_type"],
            "entry_time": str(active_trade["entry_time"]),
            "exit_time": str(df_1y.index[-1]),
            "entry": entry,
            "stop_loss": active_trade["stop_loss"],
            "target_1": active_trade["target_1"],
            "exit": round(last_close, 2),
            "outcome": "OPEN",
            "pnl_pts": round(unrealized_pts, 2),
            "pnl_pct": round(unrealized_pct, 2),
            "r_multiple": round(unrealized_r, 2),
            "bars_held": active_trade["bars_held"],
            "entry_sma50": active_trade["entry_sma50"],
            "entry_rsi14": active_trade["entry_rsi14"]
        })

    # Closed trades only for historical performance stats
    closed_trades = [t for t in trades if t["outcome"] != "OPEN"]
    total_trades = len(closed_trades)
    wins = [t for t in closed_trades if t["pnl_pct"] > 0]
    losses = [t for t in closed_trades if t["pnl_pct"] <= 0]

    win_count = len(wins)
    loss_count = len(losses)
    win_rate_pct = round((win_count / total_trades) * 100.0, 1) if total_trades > 0 else 0.0

    gross_profit_pct = sum(t["pnl_pct"] for t in wins)
    gross_loss_pct = abs(sum(t["pnl_pct"] for t in losses))
    profit_factor = round(gross_profit_pct / gross_loss_pct, 2) if gross_loss_pct > 0 else (9.99 if gross_profit_pct > 0 else 0.0)

    net_return_pct = round(sum(t["pnl_pct"] for t in closed_trades), 2)
    expectancy_r = round(float(np.mean([t["r_multiple"] for t in closed_trades])), 2) if total_trades > 0 else 0.0
    avg_hold_bars = round(float(np.mean([t["bars_held"] for t in closed_trades])), 1) if total_trades > 0 else 0.0
    avg_atr_pct = round(float(df_1y["ATR_PCT"].mean()), 2)

    cum_curve = np.cumsum([0.0] + [t["pnl_pct"] for t in closed_trades])
    running_max = np.maximum.accumulate(cum_curve)
    max_dd_pct = round(float(np.max(running_max - cum_curve)), 2)

    setup_counts = {}
    for t in closed_trades:
        st = t["setup_type"]
        setup_counts[st] = setup_counts.get(st, 0) + 1

    bh_return_pct = round(((float(df_1y["Close"].iloc[-1]) - float(df_1y["Close"].iloc[0])) / float(df_1y["Close"].iloc[0])) * 100.0, 2)

    metrics = {
        "symbol": symbol,
        "safe_symbol": s_name,
        "groups": groups,
        "period_start": str(df_1y.index[0]),
        "period_end": str(df_1y.index[-1]),
        "total_bars": len(df_1y),
        "avg_atr_pct": avg_atr_pct,
        "bh_return_pct": bh_return_pct,
        "total_trades": total_trades,
        "wins": win_count,
        "losses": loss_count,
        "win_rate_pct": win_rate_pct,
        "profit_factor": profit_factor,
        "net_return_pct": net_return_pct,
        "expectancy_r": expectancy_r,
        "max_drawdown_pct": max_dd_pct,
        "avg_hold_bars": avg_hold_bars,
        "setup_breakdown": setup_counts
    }

    score, grade, verdict = score_suitability(metrics)
    metrics["suitability_score"] = score
    metrics["grade"] = grade
    metrics["verdict"] = verdict
    metrics["is_suitable"] = grade in ("A", "B")

    return metrics, trades


def export_all_trades_csv(all_trades: list, out_dir: str) -> str:
    """Exports every simulated trade across all scanned symbols to suitability_trade.csv."""
    csv_path = os.path.join(out_dir, TRADES_CSV_FILENAME)
    columns = [
        "trade_id",
        "symbol",
        "groups",
        "signal",
        "setup_type",
        "entry_time",
        "exit_time",
        "entry",
        "stop_loss",
        "target_1",
        "exit",
        "outcome",
        "pnl_pts",
        "pnl_pct",
        "r_multiple",
        "bars_held",
        "entry_sma50",
        "entry_rsi14"
    ]

    if not all_trades:
        pd.DataFrame(columns=columns).to_csv(csv_path, index=False)
        return csv_path

    # Sort chronologically by entry_time, then symbol
    sorted_trades = sorted(all_trades, key=lambda t: (t["entry_time"], t["symbol"]))
    for idx, t in enumerate(sorted_trades, start=1):
        t["trade_id"] = idx

    df_trades = pd.DataFrame(sorted_trades)[columns]
    df_trades.to_csv(csv_path, index=False)
    return csv_path


def generate_html_report(results: list, out_dir: str, generated_at: str) -> str:
    ordered = sorted(results, key=lambda x: (x["suitability_score"], x["profit_factor"]), reverse=True)
    suitable_count = sum(1 for r in ordered if r["is_suitable"])

    rows_html = []
    for r in ordered:
        grade = r["grade"]
        badge_cls = f"grade-{grade.lower()}"
        sym_esc = html.escape(r["symbol"])
        grp_esc = html.escape(", ".join(r["groups"]) if r["groups"] else "CLI")
        ret_cls = "pos" if r["net_return_pct"] > 0 else ("neg" if r["net_return_pct"] < 0 else "")

        rows_html.append(f"""
        <tr>
          <td><strong>{sym_esc}</strong><br><span class="muted">{grp_esc}</span></td>
          <td><span class="badge {badge_cls}">Grade {grade} ({r['suitability_score']})</span></td>
          <td>{html.escape(r['verdict'])}</td>
          <td class="num">{r['total_trades']} ({r['wins']}W / {r['losses']}L)</td>
          <td class="num">{r['win_rate_pct']}%</td>
          <td class="num"><strong>{r['profit_factor']}</strong></td>
          <td class="num">{r['expectancy_r']}R</td>
          <td class="num {ret_cls}"><strong>{r['net_return_pct']:+.2f}%</strong></td>
          <td class="num">-{r['max_drawdown_pct']:.2f}%</td>
          <td class="num">{r['avg_atr_pct']}%</td>
          <td class="num">{r['avg_hold_bars']}h</td>
        </tr>
        """)

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>1-Year Hourly Trading Suitability Report</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif; background: #f4f6f9; color: #1e293b; margin: 0; padding: 16px; }}
    .container {{ max-width: 1250px; margin: 0 auto; background: #fff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 20px; }}
    h1 {{ margin: 0 0 6px 0; font-size: 1.35rem; }}
    .meta {{ color: #64748b; font-size: 0.85rem; margin-bottom: 16px; }}
    .meta a {{ color: #2563eb; text-decoration: none; font-weight: 600; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 0.86rem; }}
    th, td {{ border: 1px solid #e2e8f0; padding: 8px 10px; text-align: left; }}
    th {{ background: #f8fafc; color: #475569; font-weight: 700; }}
    td.num, th.num {{ text-align: right; }}
    .muted {{ color: #64748b; font-size: 0.76rem; }}
    .badge {{ padding: 3px 8px; border-radius: 999px; font-weight: 700; font-size: 0.78rem; display: inline-block; }}
    .grade-a {{ background: #dcfce7; color: #166534; }}
    .grade-b {{ background: #e0f2fe; color: #075985; }}
    .grade-c {{ background: #fef9c3; color: #854d0e; }}
    .grade-d {{ background: #fee2e2; color: #991b1b; }}
    .pos {{ color: #089981; }}
    .neg {{ color: #f23645; }}
  </style>
</head>
<body>
  <div class="container">
    <h1>1-Year Hourly Strategy Suitability Scan (50 SMA + S&amp;R 1:2 R:R)</h1>
    <div class="meta">Generated: {html.escape(generated_at)} &bull; Symbols Analyzed: {len(ordered)} &bull; Suitable (Grade A/B): {suitable_count} &bull; <a href="{TRADES_CSV_FILENAME}" target="_blank">Download All Trades ({TRADES_CSV_FILENAME})</a></div>
    <table>
      <thead>
        <tr>
          <th>Symbol</th>
          <th>Score / Grade</th>
          <th>Suitability Verdict</th>
          <th class="num">Trades (1Y)</th>
          <th class="num">Win Rate</th>
          <th class="num">Profit Factor</th>
          <th class="num">Expectancy</th>
          <th class="num">Net Return</th>
          <th class="num">Max DD</th>
          <th class="num">Avg 1H ATR</th>
          <th class="num">Avg Hold</th>
        </tr>
      </thead>
      <tbody>
        {"".join(rows_html)}
      </tbody>
    </table>
  </div>
</body>
</html>
"""
    html_path = os.path.join(out_dir, HTML_FILENAME)
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html_doc)
    return html_path


def main():
    parser = argparse.ArgumentParser(
        description="Analyze 1-year hourly data to evaluate stock suitability for the 1H trading strategy."
    )
    parser.add_argument(
        "symbols",
        nargs="*",
        help="Optional stock symbol(s) to analyze (e.g. WIPRO.NS HINDUNILVR.NS). Defaults to symbols_config.json."
    )
    args = parser.parse_args()

    base_dir = os.path.dirname(os.path.abspath(__file__))
    config_path = os.path.join(base_dir, CONFIG_FILE)
    data_dir = os.path.join(base_dir, DATA_DIR)
    out_dir = os.path.join(base_dir, OUTPUT_DIR)
    os.makedirs(out_dir, exist_ok=True)

    if args.symbols:
        symbols = [s.strip() for s in args.symbols if s.strip()]
        symbol_to_groups = {s: ["CLI_OVERRIDE"] for s in symbols}
        mode_label = f"CLI Override ({', '.join(symbols)})"
    else:
        _, symbols, symbol_to_groups = load_active_symbols(config_path)
        mode_label = f"Config ({CONFIG_FILE})"

    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Starting 1-Year Hourly Suitability Scan | Mode: {mode_label}")

    results = []
    all_trades = []
    failed = []

    for sym in symbols:
        try:
            res, sym_trades = analyze_symbol_1y(sym, symbol_to_groups.get(sym, []), data_dir)
            results.append(res)
            all_trades.extend(sym_trades)
        except Exception as exc:
            failed.append({"symbol": sym, "error": str(exc)})
            print(f"  [ERROR] {sym}: {exc}")

    results.sort(key=lambda x: (x["suitability_score"], x["profit_factor"]), reverse=True)

    generated_at = datetime.now().astimezone().isoformat()
    trades_csv_path = export_all_trades_csv(all_trades, out_dir)

    json_path = os.path.join(out_dir, JSON_FILENAME)
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump({
            "generated_at_ist": generated_at,
            "mode": mode_label,
            "analyzed_count": len(results),
            "suitable_count": sum(1 for r in results if r["is_suitable"]),
            "total_trades_logged": len(all_trades),
            "trades_csv": trades_csv_path,
            "results": results,
            "failed": failed
        }, f, indent=2)

    html_path = generate_html_report(results, out_dir, generated_at)

    print("\n" + "=" * 112)
    print(f"{'SYMBOL':<15} {'GRADE':<6} {'SCORE':>6} {'TRADES':>7} {'WIN%':>7} {'PF':>6} {'EXP(R)':>7} {'NET%':>8} {'ATR%':>6}  {'VERDICT'}")
    print("=" * 112)
    for r in results:
        print(
            f"{r['symbol']:<15} {r['grade']:<6} {r['suitability_score']:>6.1f} "
            f"{r['total_trades']:>7} {r['win_rate_pct']:>6.1f}% {r['profit_factor']:>6.2f} "
            f"{r['expectancy_r']:>+6.2f}R {r['net_return_pct']:>+7.2f}% {r['avg_atr_pct']:>5.2f}%  {r['verdict']}"
        )
    print("=" * 112)
    print(f"All Trades CSV : {trades_csv_path} ({len(all_trades)} trades)")
    print(f"JSON Report    : {json_path}")
    print(f"HTML Dashboard : {html_path}")


if __name__ == "__main__":
    main()