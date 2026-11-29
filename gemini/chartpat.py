"""chartpat.py - Weekly & Monthly chart pattern, ATH/ATL Star & 50/20 SMA scanner for a single symbol.
Read-only SELECT against rcstock (market/.env). Compatible with runprg.py batch runner.
"""
import os
import json
import argparse
import datetime as dt
import numpy as np
import pandas as pd
import mysql.connector

BASE_DIR = r"C:\Users\Hp\Dropbox\AppDev\rcstock"
MARKET_ENV = os.path.join(BASE_DIR, "market", ".env")

# Weekly elongated candle thresholds for Doji & Hammer/Hanging Man
WEEKLY_MIN_ATR_MULT = 1.15    # Weekly candle range (High - Low) must be >= 1.15x Weekly ATR(14)
WEEKLY_MIN_RANGE_PCT = 3.0    # Fallback minimum weekly range % if < 14 bars available


# ==============================================================================
# 1. DB CONNECTION (READ-ONLY)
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


def load_timeframe_bars(cn, security_id: int, tf: str, as_of_date: str | None = None,
                        include_partial: bool = False) -> pd.DataFrame:
    """Loads Weekly ('W') or Monthly ('M') bars joined with SMA20, SMA50, RSI14."""
    if tf == "W":
        p_tbl, i_tbl, dt_col = "price_weekly", "indicator_weekly", "week_start"
    elif tf == "M":
        p_tbl, i_tbl, dt_col = "price_monthly", "indicator_monthly", "month_start"
    else:
        raise ValueError("Timeframe must be 'W' or 'M'")

    where_clauses = ["p.security_id = %s"]
    params = [security_id]

    if not include_partial:
        where_clauses.append("COALESCE(p.is_partial, 0) = 0")

    if as_of_date:
        d_obj = dt.date.fromisoformat(as_of_date)
        if tf == "W":
            cutoff = d_obj - dt.timedelta(days=d_obj.weekday())  # Monday of D's week
            where_clauses.append(f"p.{dt_col} < %s")
            params.append(str(cutoff))
        else:
            cutoff = d_obj.replace(day=1)  # 1st of D's month
            where_clauses.append(f"p.{dt_col} < %s")
            params.append(str(cutoff))

    where_sql = " AND ".join(where_clauses)
    sql = f"""
        SELECT p.{dt_col} AS bar_date, p.open, p.high, p.low, p.close, p.volume,
               i.sma20, i.sma50, i.rsi14
        FROM {p_tbl} p
        LEFT JOIN {i_tbl} i
          ON i.security_id = p.security_id AND i.{dt_col} = p.{dt_col}
        WHERE {where_sql}
        ORDER BY p.{dt_col} ASC
    """
    df = pd.read_sql(sql, cn, params=params)
    for col in ["open", "high", "low", "close", "volume", "sma20", "sma50", "rsi14"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    if not df.empty:
        prev_c = df["close"].shift(1)
        tr = pd.concat([
            df["high"] - df["low"],
            (df["high"] - prev_c).abs(),
            (df["low"] - prev_c).abs()
        ], axis=1).max(axis=1)
        df["atr14"] = tr.ewm(alpha=1 / 14, adjust=False).mean()

    return df


# ==============================================================================
# 2. TEN CHART & SMA RULES EVALUATOR (WEEKLY & MONTHLY)
# ==============================================================================
def evaluate_rules(df: pd.DataFrame, tf_label: str) -> dict:
    """Evaluates all 10 Weekly/Monthly rules on the latest completed bar of df."""
    if df.empty or len(df) < 10:
        return {
            "Timeframe": tf_label,
            "Bar_Date": str(df["bar_date"].iloc[-1]) if not df.empty else "",
            "Close": np.nan,
            "SMA20": np.nan,
            "SMA50": np.nan,
            "Range_Pct": np.nan,
            "Range_vs_ATR": np.nan,
            "1_SR_Breakout": "Insufficient Data",
            "2_Sustain_50SMA_5Bars": False,
            "3_Support_On_50SMA": False,
            "4_Clean_Long_Shadow_Doji": False,
            "5_Clean_Hammer_HangingMan": "None",
            "6_Cross_20SMA_Above_50SMA": False,
            "7_Cross_50SMA": "None",
            "8_Evening_Star_Res_ATH": "None",
            "9_Morning_Star_Sup_ATL": "None",
            "10_ATH_LongShadow_10Pct": "None",
            "Triggered_Count": 0,
            "Summary": "Insufficient history",
        }

    curr = df.iloc[-1]
    prev = df.iloc[-2]
    c, o, h, l = curr["close"], curr["open"], curr["high"], curr["low"]
    s20, s50 = curr["sma20"], curr["sma50"]
    atr14 = curr.get("atr14", np.nan)

    rng = h - l
    body = abs(c - o)
    upper_wick = h - max(c, o)
    lower_wick = min(c, o) - l
    range_vs_atr = round(float(rng / atr14), 2) if pd.notna(atr14) and atr14 > 0 else np.nan
    range_pct = round(float((rng / l) * 100.0), 2) if l > 0 else 0.0

    # All-Time High & All-Time Low up to the current bar (zero look-ahead)
    ath = float(df["high"].max())
    atl = float(df["low"].min())

    # Stricter elongated-candle check specifically on Weekly timeframe
    is_weekly = (tf_label == "Weekly")
    if is_weekly:
        is_long_candle = (
            (pd.notna(range_vs_atr) and range_vs_atr >= WEEKLY_MIN_ATR_MULT)
            or (pd.isna(range_vs_atr) and range_pct >= WEEKLY_MIN_RANGE_PCT)
        )
    else:
        is_long_candle = True

    # --------------------------------------------------------------------------
    # RULE 1: Breaking Support / Resistance (20-bar prior swing high/low)
    # --------------------------------------------------------------------------
    lookback = df.iloc[-21:-1] if len(df) >= 21 else df.iloc[:-1]
    prior_res = float(lookback["high"].max())
    prior_sup = float(lookback["low"].min())
    if c > prior_res:
        r1_sr = f"Resistance Breakout (>{prior_res:.2f})"
    elif c < prior_sup:
        r1_sr = f"Support Breakdown (<{prior_sup:.2f})"
    else:
        r1_sr = "Inside Range"

    # --------------------------------------------------------------------------
    # RULE 2: Sustaining above 50 SMA after crossing it 5 candles ago
    # --------------------------------------------------------------------------
    r2_sustain5 = False
    if len(df) >= 7 and df["sma50"].iloc[-6:].notna().all():
        pre_cross = df.iloc[-6]
        last_5 = df.iloc[-5:]
        crossed_5_ago = (pre_cross["close"] <= pre_cross["sma50"]) and (last_5.iloc[0]["close"] > last_5.iloc[0]["sma50"])
        all_above_5 = (last_5["close"] > last_5["sma50"]).all()
        r2_sustain5 = bool(crossed_5_ago and all_above_5)

    # --------------------------------------------------------------------------
    # RULE 3: Taken support on 50 SMA
    # --------------------------------------------------------------------------
    r3_sup50 = False
    if pd.notna(s50) and s50 > 0 and len(df) >= 3:
        prev2_above = (df.iloc[-2]["close"] > df.iloc[-2]["sma50"]) and (df.iloc[-3]["close"] > df.iloc[-3]["sma50"])
        touched_50 = (l <= s50 * 1.015) and (l >= s50 * 0.965)
        closed_above = c > s50
        r3_sup50 = bool(prev2_above and touched_50 and closed_above)

    # --------------------------------------------------------------------------
    # RULE 4: Clean Long Shadow Doji (requires elongated candle on Weekly)
    # --------------------------------------------------------------------------
    r4_doji = False
    if rng > 0 and is_long_candle:
        min_shadow_ratio = 0.65 if is_weekly else 0.60
        is_doji_body = (body / rng) <= 0.12
        has_long_shadow = (max(upper_wick, lower_wick) / rng) >= min_shadow_ratio
        r4_doji = bool(is_doji_body and has_long_shadow)

    # --------------------------------------------------------------------------
    # RULE 5: Clean Hammer or Hanging Man (requires elongated candle & deeper tail on Weekly)
    # --------------------------------------------------------------------------
    r5_hammer = "None"
    if rng > 0 and body > 0 and is_long_candle:
        max_body_ratio = 0.25 if is_weekly else 0.30
        min_wick_mult = 2.5 if is_weekly else 2.2
        small_body = (body / rng) <= max_body_ratio
        long_lower = lower_wick >= (min_wick_mult * body)
        clean_top = (upper_wick / rng) <= 0.10
        if small_body and long_lower and clean_top:
            ref_close = df.iloc[-6]["close"] if len(df) >= 6 else df.iloc[0]["close"]
            if c < ref_close:
                r5_hammer = "Clean Hammer"
            else:
                r5_hammer = "Clean Hanging Man"

    # --------------------------------------------------------------------------
    # RULE 6: Chart 20 SMA Cross when Price is Above 50 SMA
    # --------------------------------------------------------------------------
    r6_cross20 = False
    if pd.notna(s20) and pd.notna(s50) and pd.notna(prev["sma20"]):
        crossed_up_20 = (prev["close"] <= prev["sma20"]) and (c > s20)
        above_50 = c > s50
        r6_cross20 = bool(crossed_up_20 and above_50)

    # --------------------------------------------------------------------------
    # RULE 7: Chart Cross 50 SMA (Bullish or Bearish Cross)
    # --------------------------------------------------------------------------
    r7_cross50 = "None"
    if pd.notna(s50) and pd.notna(prev["sma50"]):
        if prev["close"] <= prev["sma50"] and c > s50:
            r7_cross50 = "Bullish Cross (>50 SMA)"
        elif prev["close"] >= prev["sma50"] and c < s50:
            r7_cross50 = "Bearish Cross (<50 SMA)"

    # --------------------------------------------------------------------------
    # RULE 8: Good-Quality Evening Star near Resistance or Middle High at ATH
    # Bar[-3]: Strong Green | Bar[-2]: Small Star touching Res/ATH | Bar[-1]: Strong Red closing < Bar[-3] midpoint
    # --------------------------------------------------------------------------
    r8_evening_star = "None"
    if len(df) >= 5:
        b1, b2, b3 = df.iloc[-3], df.iloc[-2], df.iloc[-1]
        r1 = b1["high"] - b1["low"]
        r2 = b2["high"] - b2["low"]
        r3 = b3["high"] - b3["low"]
        if r1 > 0 and r2 > 0 and r3 > 0:
            b1_strong_bull = (b1["close"] > b1["open"]) and ((b1["close"] - b1["open"]) / r1 >= 0.50)
            b2_small_star = (abs(b2["close"] - b2["open"]) / r2 <= 0.35)
            b1_mid = (b1["open"] + b1["close"]) / 2.0
            b3_strong_bear = (
                (b3["close"] < b3["open"])
                and ((b3["open"] - b3["close"]) / r3 >= 0.45)
                and (b3["close"] < b1_mid)
            )
            if b1_strong_bull and b2_small_star and b3_strong_bear:
                # Reference resistance before the 3-bar pattern
                res_lookback = df.iloc[-23:-3] if len(df) >= 23 else df.iloc[:-3]
                res_level = float(res_lookback["high"].max()) if not res_lookback.empty else prior_res
                mid_high = float(b2["high"])
                if mid_high >= ath * 0.99:
                    r8_evening_star = f"Evening Star @ ATH ({mid_high:.2f})"
                elif mid_high >= res_level * 0.985:
                    r8_evening_star = f"Evening Star @ Res ({res_level:.2f})"

    # --------------------------------------------------------------------------
    # RULE 9: Good-Quality Morning Star at Support or Middle Low at ATL
    # Bar[-3]: Strong Red | Bar[-2]: Small Star touching Sup/ATL | Bar[-1]: Strong Green closing > Bar[-3] midpoint
    # --------------------------------------------------------------------------
    r9_morning_star = "None"
    if len(df) >= 5:
        b1, b2, b3 = df.iloc[-3], df.iloc[-2], df.iloc[-1]
        r1 = b1["high"] - b1["low"]
        r2 = b2["high"] - b2["low"]
        r3 = b3["high"] - b3["low"]
        if r1 > 0 and r2 > 0 and r3 > 0:
            b1_strong_bear = (b1["close"] < b1["open"]) and ((b1["open"] - b1["close"]) / r1 >= 0.50)
            b2_small_star = (abs(b2["close"] - b2["open"]) / r2 <= 0.35)
            b1_mid = (b1["open"] + b1["close"]) / 2.0
            b3_strong_bull = (
                (b3["close"] > b3["open"])
                and ((b3["close"] - b3["open"]) / r3 >= 0.45)
                and (b3["close"] > b1_mid)
            )
            if b1_strong_bear and b2_small_star and b3_strong_bull:
                sup_lookback = df.iloc[-23:-3] if len(df) >= 23 else df.iloc[:-3]
                sup_level = float(sup_lookback["low"].min()) if not sup_lookback.empty else prior_sup
                mid_low = float(b2["low"])
                if mid_low <= atl * 1.01:
                    r9_morning_star = f"Morning Star @ ATL ({mid_low:.2f})"
                elif mid_low <= sup_level * 1.015:
                    r9_morning_star = f"Morning Star @ Sup ({sup_level:.2f})"

    # --------------------------------------------------------------------------
    # RULE 10: Long Shadow Candle at All-Time High with (High - Low) Move > 10%
    # --------------------------------------------------------------------------
    r10_ath_long_shadow = "None"
    if rng > 0 and l > 0:
        is_at_ath = (h >= ath * 0.995)
        move_gt_10pct = (range_pct > 10.0)
        dom_shadow = max(upper_wick, lower_wick)
        has_long_wick = (dom_shadow / rng) >= 0.55
        if is_at_ath and move_gt_10pct and has_long_wick:
            wick_side = "Upper Shadow" if upper_wick >= lower_wick else "Lower Shadow"
            r10_ath_long_shadow = f"ATH Long {wick_side} ({range_pct:.1f}% range)"

    # Build human-readable summary of active signals
    triggers = []
    if r1_sr != "Inside Range":
        triggers.append(r1_sr)
    if r2_sustain5:
        triggers.append("Sustaining >50SMA (5 bars)")
    if r3_sup50:
        triggers.append("Support on 50SMA")
    if r4_doji:
        triggers.append("Clean Long Shadow Doji")
    if r5_hammer != "None":
        triggers.append(r5_hammer)
    if r6_cross20:
        triggers.append("20SMA Cross (>50SMA)")
    if r7_cross50 != "None":
        triggers.append(r7_cross50)
    if r8_evening_star != "None":
        triggers.append(r8_evening_star)
    if r9_morning_star != "None":
        triggers.append(r9_morning_star)
    if r10_ath_long_shadow != "None":
        triggers.append(r10_ath_long_shadow)

    return {
        "Timeframe": tf_label,
        "Bar_Date": str(curr["bar_date"]),
        "Close": round(float(c), 2),
        "SMA20": round(float(s20), 2) if pd.notna(s20) else np.nan,
        "SMA50": round(float(s50), 2) if pd.notna(s50) else np.nan,
        "Range_Pct": range_pct,
        "Range_vs_ATR": range_vs_atr,
        "1_SR_Breakout": r1_sr,
        "2_Sustain_50SMA_5Bars": r2_sustain5,
        "3_Support_On_50SMA": r3_sup50,
        "4_Clean_Long_Shadow_Doji": r4_doji,
        "5_Clean_Hammer_HangingMan": r5_hammer,
        "6_Cross_20SMA_Above_50SMA": r6_cross20,
        "7_Cross_50SMA": r7_cross50,
        "8_Evening_Star_Res_ATH": r8_evening_star,
        "9_Morning_Star_Sup_ATL": r9_morning_star,
        "10_ATH_LongShadow_10Pct": r10_ath_long_shadow,
        "Triggered_Count": len(triggers),
        "Summary": " | ".join(triggers) if triggers else "No active signal",
    }


# ==============================================================================
# 3. PUBLIC CALLABLE INTERFACE (USED BY runprg.py AND CLI)
# ==============================================================================
def analyze_symbol(cn, symbol: str, as_of_date: str | None = None, include_partial: bool = False) -> list[dict]:
    """Returns a list of 2 dicts (Weekly & Monthly evaluation) for the given symbol."""
    meta = get_security_meta(cn, symbol)
    sid = int(meta["security_id"])

    rows = []
    for tf_code, tf_name in [("W", "Weekly"), ("M", "Monthly")]:
        bars = load_timeframe_bars(cn, sid, tf_code, as_of_date=as_of_date, include_partial=include_partial)
        res = evaluate_rules(bars, tf_name)
        summary_val = res.pop("Summary", "")
        rows.append({
            "Symbol": meta["symbol"],
            "Summary": summary_val,
            "Industry": meta["industry"] if pd.notna(meta["industry"]) else "",
            **res,
        })
    return rows

def main():
    parser = argparse.ArgumentParser(description="Weekly & Monthly 10-Rule Chart Pattern Analyzer for one symbol.")
    parser.add_argument("symbol", type=str, help="NSE Symbol (e.g., RELIANCE, TCS, MARUTI)")
    parser.add_argument("--date", type=str, default=None, help="As-of date YYYY-MM-DD (uses completed bars before D)")
    parser.add_argument("--include-partial", action="store_true", help="Include running partial week/month bar")
    parser.add_argument("--json", action="store_true", help="Output raw JSON for runner integration")
    args = parser.parse_args()

    sym = args.symbol.strip().upper()
    cn = get_rcstock_conn()
    try:
        results = analyze_symbol(cn, sym, as_of_date=args.date, include_partial=args.include_partial)
    finally:
        cn.close()

    if args.json:
        print(json.dumps(results, default=str))
        return

    df = pd.DataFrame(results)
    print(f"\n=== WEEKLY & MONTHLY CHART PATTERN ANALYSIS: {sym} ===")
    print(df.to_string(index=False))


if __name__ == "__main__":
    main()