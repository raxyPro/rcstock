"""dailypat.py - Daily classical chart pattern scanner (single-date or from/to date range).
Detects: Double Top/Bottom, Head & Shoulders (Regular/Inverse), Cup & Handle,
Triangles (Ascending/Descending/Symmetrical), Wedges (Rising/Falling), and Flags.
Read-only SELECT against rcstock (market/.env). Compatible with runprg.py batch runner.
"""
import argparse
import json
import os
import warnings
import mysql.connector
import numpy as np
import pandas as pd
from scipy.signal import argrelextrema
from scipy.stats import linregress

warnings.filterwarnings("ignore", message=".*pandas only supports SQLAlchemy.*")

BASE_DIR = r"C:\Users\Hp\Dropbox\AppDev\rcstock"
MARKET_ENV = os.path.join(BASE_DIR, "market", ".env")

# Lookback & pivot sensitivity defaults
DAILY_LOOKBACK_BARS = 320     # Warmup bars required before from_date (~15 months)
PIVOT_ORDER_SHORT = 5         # 5-bar swing window (Flags, short Triangles/Wedges)
PIVOT_ORDER_MAJOR = 12        # 12-bar swing window (Double Top/Bottom, H&S, Cup & Handle)
BREAKOUT_RECENCY_BARS = 5     # Pattern breakout window relative to evaluated bar


# ==============================================================================
# 1. DB CONNECTION & DAILY DATA LOADER (READ-ONLY)
# ==============================================================================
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


def get_security_meta(cn, symbol: str) -> dict:
    sql = """
        SELECT security_id, symbol, name, industry
        FROM security
        WHERE symbol = %s AND active = 1
        ORDER BY CASE WHEN sec_type = 'EQ' THEN 0 ELSE 1 END
        LIMIT 1
    """
    df = pd.read_sql(sql, cn, params=[symbol])
    if df.empty:
        raise ValueError(f"Active symbol '{symbol}' not found in rcstock.security")
    return df.iloc[0].to_dict()


def load_daily_bars_range(
    cn,
    security_id: int,
    from_date: str | None = None,
    to_date: str | None = None,
    warmup_bars: int = DAILY_LOOKBACK_BARS,
) -> pd.DataFrame:
    """Loads daily bars up to `to_date` including `warmup_bars` prior to `from_date`."""
    where_clauses = ["p.security_id = %s"]
    params: list = [security_id]

    if to_date:
        where_clauses.append("p.trade_date <= %s")
        params.append(to_date)

    where_sql = " AND ".join(where_clauses)

    if from_date:
        # Fetch warmup bars strictly before from_date + all bars in [from_date, to_date]
        sql_warmup = f"""
            SELECT p.trade_date AS bar_date, p.open, p.high, p.low, p.close, p.volume
            FROM price_daily p
            WHERE p.security_id = %s AND p.trade_date < %s
            ORDER BY p.trade_date DESC
            LIMIT {int(warmup_bars)}
        """
        df_pre = pd.read_sql(sql_warmup, cn, params=[security_id, from_date])
        df_pre = df_pre.iloc[::-1].reset_index(drop=True)

        sql_range = f"""
            SELECT p.trade_date AS bar_date, p.open, p.high, p.low, p.close, p.volume
            FROM price_daily p
            WHERE {where_sql} AND p.trade_date >= %s
            ORDER BY p.trade_date ASC
        """
        df_rng = pd.read_sql(sql_range, cn, params=[*params, from_date])
        df = pd.concat([df_pre, df_rng], ignore_index=True)
    else:
        sql = f"""
            SELECT p.trade_date AS bar_date, p.open, p.high, p.low, p.close, p.volume
            FROM price_daily p
            WHERE {where_sql}
            ORDER BY p.trade_date DESC
            LIMIT {int(warmup_bars)}
        """
        df = pd.read_sql(sql, cn, params=params)
        df = df.iloc[::-1].reset_index(drop=True)

    if df.empty:
        return df

    df["bar_date_str"] = df["bar_date"].astype(str)
    for col in ["open", "high", "low", "close", "volume"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df["vol_sma20"] = df["volume"].rolling(20, min_periods=5).mean()
    return df


# ==============================================================================
# 2. SCIPY SWING-PIVOT EXTRACTION
# ==============================================================================
def extract_pivots(df: pd.DataFrame, order: int) -> list[dict]:
    """Extracts alternating swing highs ('H') and swing lows ('L') using scipy.signal.argrelextrema."""
    highs = df["high"].to_numpy()
    lows = df["low"].to_numpy()

    hi_idx = argrelextrema(highs, np.greater_equal, order=order)[0]
    lo_idx = argrelextrema(lows, np.less_equal, order=order)[0]

    raw = []
    for idx in hi_idx:
        raw.append({"idx": int(idx), "date": df["bar_date_str"].iloc[idx], "price": float(highs[idx]), "type": "H"})
    for idx in lo_idx:
        raw.append({"idx": int(idx), "date": df["bar_date_str"].iloc[idx], "price": float(lows[idx]), "type": "L"})

    raw.sort(key=lambda x: x["idx"])

    cleaned = []
    for p in raw:
        if not cleaned:
            cleaned.append(p)
            continue
        last = cleaned[-1]
        if p["type"] == last["type"]:
            if p["type"] == "H" and p["price"] >= last["price"]:
                cleaned[-1] = p
            elif p["type"] == "L" and p["price"] <= last["price"]:
                cleaned[-1] = p
        else:
            cleaned.append(p)
    return cleaned


def _recent_breakout_bar(df: pd.DataFrame, level: float, direction: str,
                         lookback: int = BREAKOUT_RECENCY_BARS) -> tuple[bool, str | None]:
    """Checks if close crossed 'level' within the last `lookback` bars and still holds it."""
    sub = df.iloc[-lookback:]
    curr_close = float(df["close"].iloc[-1])
    if direction == "UP":
        if curr_close <= level:
            return False, None
        pre_close = float(df["close"].iloc[-lookback - 1]) if len(df) > lookback else curr_close
        if pre_close > level * 1.01:
            return False, None
        crossed = sub[sub["close"] > level]
        if not crossed.empty:
            return True, str(crossed["bar_date_str"].iloc[0])
    elif direction == "DOWN":
        if curr_close >= level:
            return False, None
        pre_close = float(df["close"].iloc[-lookback - 1]) if len(df) > lookback else curr_close
        if pre_close < level * 0.99:
            return False, None
        crossed = sub[sub["close"] < level]
        if not crossed.empty:
            return True, str(crossed["bar_date_str"].iloc[0])
    return False, None


# ==============================================================================
# 3. CLASSICAL PATTERN DETECTORS (ZERO-LOOKAHEAD ON SLICE `df`)
# ==============================================================================
def detect_double_top_bottom(df: pd.DataFrame, pivots: list[dict]) -> list[dict]:
    found = []
    if len(pivots) < 3:
        return found

    p1, p2, p3 = pivots[-3], pivots[-2], pivots[-1]

    # Double Bottom: L1 -> H1 -> L2
    if [p1["type"], p2["type"], p3["type"]] == ["L", "H", "L"]:
        depth_pct = (p2["price"] - min(p1["price"], p3["price"])) / p2["price"]
        bottom_diff = abs(p1["price"] - p3["price"]) / p1["price"]
        if depth_pct >= 0.06 and bottom_diff <= 0.025 and (p3["idx"] - p1["idx"]) >= 12:
            neckline = p2["price"]
            is_brk, brk_dt = _recent_breakout_bar(df, neckline, "UP", lookback=8)
            if is_brk:
                target = round(neckline + (neckline - min(p1["price"], p3["price"])), 2)
                found.append({
                    "Pattern": "Double Bottom",
                    "Bias": "Bullish",
                    "Trigger_Date": brk_dt,
                    "Neckline_Trigger": round(neckline, 2),
                    "Target": target,
                    "Stop_Loss": round(min(p1["price"], p3["price"]) * 0.99, 2),
                })

    # Double Top: H1 -> L1 -> H2
    if [p1["type"], p2["type"], p3["type"]] == ["H", "L", "H"]:
        height_pct = (max(p1["price"], p3["price"]) - p2["price"]) / max(p1["price"], p3["price"])
        top_diff = abs(p1["price"] - p3["price"]) / p1["price"]
        if height_pct >= 0.06 and top_diff <= 0.025 and (p3["idx"] - p1["idx"]) >= 12:
            neckline = p2["price"]
            is_brk, brk_dt = _recent_breakout_bar(df, neckline, "DOWN", lookback=8)
            if is_brk:
                target = round(neckline - (max(p1["price"], p3["price"]) - neckline), 2)
                found.append({
                    "Pattern": "Double Top",
                    "Bias": "Bearish",
                    "Trigger_Date": brk_dt,
                    "Neckline_Trigger": round(neckline, 2),
                    "Target": target,
                    "Stop_Loss": round(max(p1["price"], p3["price"]) * 1.01, 2),
                })
    return found


def detect_head_and_shoulders(df: pd.DataFrame, pivots: list[dict]) -> list[dict]:
    found = []
    if len(pivots) < 5:
        return found

    p1, p2, p3, p4, p5 = pivots[-5:]

    # Inverse Head & Shoulders: L1 -> H1 -> L2 (Head) -> H2 -> L3
    if [p1["type"], p2["type"], p3["type"], p4["type"], p5["type"]] == ["L", "H", "L", "H", "L"]:
        head_is_lowest = (p3["price"] < p1["price"] * 0.97) and (p3["price"] < p5["price"] * 0.97)
        shoulders_balanced = abs(p1["price"] - p5["price"]) / p3["price"] <= 0.045
        neckline_flat = abs(p2["price"] - p4["price"]) / p2["price"] <= 0.04
        if head_is_lowest and shoulders_balanced and neckline_flat:
            neckline = max(p2["price"], p4["price"])
            is_brk, brk_dt = _recent_breakout_bar(df, neckline, "UP", lookback=10)
            if is_brk:
                target = round(neckline + (neckline - p3["price"]), 2)
                found.append({
                    "Pattern": "Inverse Head & Shoulders",
                    "Bias": "Bullish",
                    "Trigger_Date": brk_dt,
                    "Neckline_Trigger": round(neckline, 2),
                    "Target": target,
                    "Stop_Loss": round(p5["price"] * 0.985, 2),
                })

    # Bearish Head & Shoulders: H1 -> L1 -> H2 (Head) -> L2 -> H3
    if [p1["type"], p2["type"], p3["type"], p4["type"], p5["type"]] == ["H", "L", "H", "L", "H"]:
        head_is_highest = (p3["price"] > p1["price"] * 1.03) and (p3["price"] > p5["price"] * 1.03)
        shoulders_balanced = abs(p1["price"] - p5["price"]) / p3["price"] <= 0.045
        neckline_flat = abs(p2["price"] - p4["price"]) / p2["price"] <= 0.04
        if head_is_highest and shoulders_balanced and neckline_flat:
            neckline = min(p2["price"], p4["price"])
            is_brk, brk_dt = _recent_breakout_bar(df, neckline, "DOWN", lookback=10)
            if is_brk:
                target = round(neckline - (p3["price"] - neckline), 2)
                found.append({
                    "Pattern": "Head & Shoulders",
                    "Bias": "Bearish",
                    "Trigger_Date": brk_dt,
                    "Neckline_Trigger": round(neckline, 2),
                    "Target": target,
                    "Stop_Loss": round(p5["price"] * 1.015, 2),
                })
    return found


def detect_cup_and_handle(df: pd.DataFrame) -> list[dict]:
    found = []
    n = len(df)
    if n < 80:
        return found

    curr_close = float(df["close"].iloc[-1])
    prev_close = float(df["close"].iloc[-2])

    handle_win = df.iloc[-35:-1]
    right_rim_idx = int(handle_win["high"].idxmax())
    right_rim = float(df["high"].iloc[right_rim_idx])
    handle_low = float(df["low"].iloc[right_rim_idx:].min())

    cup_search = df.iloc[max(0, right_rim_idx - 250):max(0, right_rim_idx - 40)]
    if cup_search.empty:
        return found

    left_rim_idx = int(cup_search["high"].idxmax())
    left_rim = float(df["high"].iloc[left_rim_idx])

    if abs(left_rim - right_rim) / left_rim > 0.04:
        return found

    cup_slice = df.iloc[left_rim_idx:right_rim_idx + 1]
    cup_bottom = float(cup_slice["low"].min())
    cup_depth = right_rim - cup_bottom
    cup_depth_pct = cup_depth / right_rim
    handle_drop_pct = (right_rim - handle_low) / right_rim

    if 0.12 <= cup_depth_pct <= 0.50 and handle_drop_pct <= 0.16 and (right_rim - handle_low) <= 0.45 * cup_depth:
        neckline = round(right_rim, 2)
        # Trigger exact breakout bar (or within 3 bars if not yet recorded)
        if prev_close <= neckline and curr_close > neckline:
            target = round(neckline + cup_depth, 2)
            found.append({
                "Pattern": "Cup & Handle",
                "Bias": "Bullish",
                "Trigger_Date": str(df["bar_date_str"].iloc[-1]),
                "Neckline_Trigger": neckline,
                "Target": target,
                "Stop_Loss": round(handle_low * 0.99, 2),
            })
    return found


def detect_triangles_and_wedges(df: pd.DataFrame, pivots: list[dict]) -> list[dict]:
    found = []
    highs = [p for p in pivots if p["type"] == "H"][-3:]
    lows = [p for p in pivots if p["type"] == "L"][-3:]
    if len(highs) < 2 or len(lows) < 2:
        return found

    span = max(highs[-1]["idx"], lows[-1]["idx"]) - min(highs[0]["idx"], lows[0]["idx"])
    if span < 15 or span > 120:
        return found

    hx = np.array([p["idx"] for p in highs], dtype=float)
    hy = np.array([p["price"] for p in highs], dtype=float)
    lx = np.array([p["idx"] for p in lows], dtype=float)
    ly = np.array([p["price"] for p in lows], dtype=float)

    res_slope, res_int, _, _, _ = linregress(hx, hy)
    sup_slope, sup_int, _, _, _ = linregress(lx, ly)

    curr_idx = float(len(df) - 1)
    curr_close = float(df["close"].iloc[-1])
    prev_close = float(df["close"].iloc[-2])

    r_pct_slope = (res_slope / curr_close) * 100.0
    s_pct_slope = (sup_slope / curr_close) * 100.0

    upper_now = res_slope * curr_idx + res_int
    lower_now = sup_slope * curr_idx + sup_int
    upper_prev = res_slope * (curr_idx - 1) + res_int
    lower_prev = sup_slope * (curr_idx - 1) + sup_int

    if r_pct_slope >= s_pct_slope:
        return found

    pat_name = None
    if abs(r_pct_slope) <= 0.04 and s_pct_slope > 0.06:
        pat_name = "Ascending Triangle"
    elif r_pct_slope < -0.06 and abs(s_pct_slope) <= 0.04:
        pat_name = "Descending Triangle"
    elif r_pct_slope < -0.04 and s_pct_slope > 0.04:
        pat_name = "Symmetrical Triangle"
    elif r_pct_slope < -0.08 and s_pct_slope < -0.03 and r_pct_slope < s_pct_slope:
        pat_name = "Falling Wedge"
    elif r_pct_slope > 0.03 and s_pct_slope > 0.08 and s_pct_slope > r_pct_slope:
        pat_name = "Rising Wedge"

    if not pat_name:
        return found

    pattern_height = abs((res_slope * min(hx[0], lx[0]) + res_int) - (sup_slope * min(hx[0], lx[0]) + sup_int))

    if prev_close <= upper_prev and curr_close > upper_now:
        found.append({
            "Pattern": pat_name,
            "Bias": "Bullish",
            "Trigger_Date": str(df["bar_date_str"].iloc[-1]),
            "Neckline_Trigger": round(upper_now, 2),
            "Target": round(upper_now + pattern_height, 2),
            "Stop_Loss": round(lower_now * 0.99, 2),
        })
    elif prev_close >= lower_prev and curr_close < lower_now:
        found.append({
            "Pattern": pat_name,
            "Bias": "Bearish",
            "Trigger_Date": str(df["bar_date_str"].iloc[-1]),
            "Neckline_Trigger": round(lower_now, 2),
            "Target": round(lower_now - pattern_height, 2),
            "Stop_Loss": round(upper_now * 1.01, 2),
        })
    return found


def detect_flags(df: pd.DataFrame) -> list[dict]:
    found = []
    if len(df) < 30:
        return found

    curr_close = float(df["close"].iloc[-1])
    prev_close = float(df["close"].iloc[-2])

    for flag_len in (6, 9, 12):
        flag_df = df.iloc[-flag_len - 1:-1]
        pole_df = df.iloc[-flag_len - 10:-flag_len]
        if len(pole_df) < 5:
            continue

        pole_low = float(pole_df["low"].min())
        pole_high = float(pole_df["high"].max())
        pole_move_pct = (pole_high - pole_low) / pole_low

        flag_high = float(flag_df["high"].max())
        flag_low = float(flag_df["low"].min())
        flag_range_pct = (flag_high - flag_low) / flag_high

        if (
            pole_df["close"].iloc[-1] > pole_df["close"].iloc[0]
            and pole_move_pct >= 0.10
            and flag_range_pct <= pole_move_pct * 0.45
            and flag_low >= pole_low + 0.55 * (pole_high - pole_low)
            and prev_close <= flag_high
            and curr_close > flag_high
        ):
            found.append({
                "Pattern": "Bullish Flag",
                "Bias": "Bullish",
                "Trigger_Date": str(df["bar_date_str"].iloc[-1]),
                "Neckline_Trigger": round(flag_high, 2),
                "Target": round(flag_high + (pole_high - pole_low), 2),
                "Stop_Loss": round(flag_low * 0.99, 2),
            })
            break

        if (
            pole_df["close"].iloc[-1] < pole_df["close"].iloc[0]
            and pole_move_pct >= 0.10
            and flag_range_pct <= pole_move_pct * 0.45
            and flag_high <= pole_high - 0.55 * (pole_high - pole_low)
            and prev_close >= flag_low
            and curr_close < flag_low
        ):
            found.append({
                "Pattern": "Bearish Flag",
                "Bias": "Bearish",
                "Trigger_Date": str(df["bar_date_str"].iloc[-1]),
                "Neckline_Trigger": round(flag_low, 2),
                "Target": round(flag_low - (pole_high - pole_low), 2),
                "Stop_Loss": round(flag_high * 1.01, 2),
            })
            break

    return found


def _evaluate_slice(df_slice: pd.DataFrame) -> list[dict]:
    """Runs all classical detectors on a zero-lookahead daily slice ending at df_slice.iloc[-1]."""
    if len(df_slice) < 40:
        return []

    pivots_major = extract_pivots(df_slice, order=PIVOT_ORDER_MAJOR)
    pivots_short = extract_pivots(df_slice, order=PIVOT_ORDER_SHORT)

    detected = []
    detected.extend(detect_double_top_bottom(df_slice, pivots_major))
    detected.extend(detect_head_and_shoulders(df_slice, pivots_major))
    detected.extend(detect_cup_and_handle(df_slice))
    detected.extend(detect_triangles_and_wedges(df_slice, pivots_short))
    detected.extend(detect_flags(df_slice))
    return detected


# ==============================================================================
# 4. PUBLIC CALLABLE INTERFACE (SINGLE DATE OR FROM -> TO RANGE)
# ==============================================================================
def analyze_symbol(
    cn,
    symbol: str,
    as_of_date: str | None = None,
    from_date: str | None = None,
    to_date: str | None = None,
) -> list[dict]:
    """
    Evaluates Daily classical chart patterns for one NSE symbol.
    - If `from_date` is provided, walks every bar in [from_date, to_date] without look-ahead
      and returns all triggered pattern events inside that date range.
    - Otherwise evaluates the single latest bar up to `to_date` / `as_of_date`.
    """
    meta = get_security_meta(cn, symbol)
    sid = int(meta["security_id"])
    industry = meta["industry"] if pd.notna(meta["industry"]) else ""

    end_dt = to_date or as_of_date
    df = load_daily_bars_range(cn, sid, from_date=from_date, to_date=end_dt, warmup_bars=DAILY_LOOKBACK_BARS)

    if df.empty or len(df) < 40:
        return [{
            "Symbol": meta["symbol"],
            "Eval_Date": str(df["bar_date_str"].iloc[-1]) if not df.empty else (end_dt or ""),
            "Trigger_Date": "",
            "Pattern": "None",
            "Bias": "",
            "Close": np.nan,
            "Neckline_Trigger": np.nan,
            "Target": np.nan,
            "Stop_Loss": np.nan,
            "Vol_Ratio": np.nan,
            "Summary": "Insufficient daily history",
            "Industry": industry,
        }]

    # Determine bar indices to evaluate
    if from_date:
        eval_indices = df.index[df["bar_date_str"] >= from_date].tolist()
    else:
        eval_indices = [len(df) - 1]

    events = []
    seen_event_keys = set()  # Deduplicate (Pattern, Trigger_Date, Neckline_Trigger) across range

    for idx in eval_indices:
        # Keep rolling window of up to DAILY_LOOKBACK_BARS ending at idx (strict zero look-ahead)
        start_idx = max(0, idx - DAILY_LOOKBACK_BARS + 1)
        df_slice = df.iloc[start_idx:idx + 1].reset_index(drop=True)
        eval_dt = str(df_slice["bar_date_str"].iloc[-1])
        curr = df_slice.iloc[-1]
        vol_sma20 = curr["vol_sma20"]
        vol_ratio = round(float(curr["volume"] / vol_sma20), 2) if pd.notna(vol_sma20) and vol_sma20 > 0 else np.nan

        pats = _evaluate_slice(df_slice)
        for p in pats:
            trig_dt = p["Trigger_Date"] or eval_dt
            # In range mode, only keep patterns whose actual trigger date falls inside [from_date, end_dt]
            if from_date and trig_dt < from_date:
                continue

            dedup_key = (p["Pattern"], trig_dt, round(p["Neckline_Trigger"], 1))
            if dedup_key in seen_event_keys:
                continue
            seen_event_keys.add(dedup_key)

            events.append({
                "Symbol": meta["symbol"],
                "Eval_Date": eval_dt,
                "Trigger_Date": trig_dt,
                "Pattern": p["Pattern"],
                "Bias": p["Bias"],
                "Close": round(float(curr["close"]), 2),
                "Neckline_Trigger": p["Neckline_Trigger"],
                "Target": p["Target"],
                "Stop_Loss": p["Stop_Loss"],
                "Vol_Ratio": vol_ratio,
                "Summary": f"{p['Pattern']} [{p['Bias']} | Trig:{p['Neckline_Trigger']} -> Tgt:{p['Target']} | SL:{p['Stop_Loss']}]",
                "Industry": industry,
            })

    if not events:
        last_bar = df.iloc[-1]
        vol_sma20 = last_bar["vol_sma20"]
        vol_ratio = round(float(last_bar["volume"] / vol_sma20), 2) if pd.notna(vol_sma20) and vol_sma20 > 0 else np.nan
        return [{
            "Symbol": meta["symbol"],
            "Eval_Date": str(last_bar["bar_date_str"]),
            "Trigger_Date": "",
            "Pattern": "None",
            "Bias": "",
            "Close": round(float(last_bar["close"]), 2),
            "Neckline_Trigger": np.nan,
            "Target": np.nan,
            "Stop_Loss": np.nan,
            "Vol_Ratio": vol_ratio,
            "Summary": f"No classical pattern in range ({from_date or 'latest'} -> {end_dt or last_bar['bar_date_str']})",
            "Industry": industry,
        }]

    return events


def main():
    parser = argparse.ArgumentParser(description="Daily Classical Chart Pattern Scanner (Single Date or Range).")
    parser.add_argument("symbol", type=str, help="NSE Symbol (e.g., ETERNAL, GAIL, FEDERALBNK)")
    parser.add_argument("--from", dest="from_date", type=str, default=None, help="Start date YYYY-MM-DD for range scan")
    parser.add_argument("--to", dest="to_date", type=str, default=None, help="End date YYYY-MM-DD for range scan")
    parser.add_argument("--date", type=str, default=None, help="Single as-of date YYYY-MM-DD (if --from/--to not set)")
    parser.add_argument("--json", action="store_true", help="Output raw JSON for runner integration")
    args = parser.parse_args()

    sym = args.symbol.strip().upper()
    cn = get_rcstock_conn()
    try:
        results = analyze_symbol(
            cn,
            sym,
            as_of_date=args.date,
            from_date=args.from_date,
            to_date=args.to_date,
        )
    finally:
        cn.close()

    if args.json:
        print(json.dumps(results, default=str))
        return

    df = pd.DataFrame(results).drop(columns=["Summary", "Industry"])
    range_lbl = f"{args.from_date or 'Latest'} -> {args.to_date or args.date or 'Latest'}"
    print(f"\n=== DAILY CLASSICAL PATTERN SCAN: {sym} ({range_lbl}) ===")
    print(df.to_string(index=False))


if __name__ == "__main__":
    main()