"""cal_deals.py - Cash Market Regime (Daily/Weekly ADX + Bollinger Bands) & Option Calendar/Diagonal Finder.
Reads cash bars from rcstock (via market/.env) and EOD option chain from stockdata.tblfo (via trade/.env or web/.env).
Strictly read-only (SELECT only) with zero look-ahead.
"""
import os
import warnings
import argparse
import itertools
import datetime as dt
import numpy as np
import pandas as pd
from scipy.stats import norm
from scipy.optimize import brentq
import mysql.connector

warnings.filterwarnings("ignore", message=".*pandas only supports SQLAlchemy connectable.*")

# ==============================================================================
# 1. PATHS & INDEX PROFILES
# ==============================================================================
BASE_DIR = r"C:\Users\Hp\Dropbox\AppDev\rcstock"
MARKET_ENV = os.path.join(BASE_DIR, "market", ".env")
TRADE_ENV = os.path.join(BASE_DIR, "trade", ".env")
WEB_ENV = os.path.join(BASE_DIR, "web", ".env")
OUTPUT_DIR = os.path.join(BASE_DIR, "gemini", "output", "cal_deals")

RISK_FREE_RATE = 0.0675

# Explicit mapping from tblfo.sym -> rcstock.security.symbol
FO_TO_CASH_INDEX = {
    "NIFTY": "NIFTY 50",
    "BANKNIFTY": "NIFTY BANK",
}

INDEX_PROFILES = {
    "NIFTY": {
        "strike_range_pct": 3.5,
        "max_strike_diff_pct": 1.5,
        "major_step": 100,
        "min_near_tvol": 2000,
        "min_far_tvol": 300,
        "min_near_oi": 10000,
        "min_far_oi": 2000,
        "min_debit": 25.0,
        "max_debit_ratio": 0.65,
        "max_vt_days": 8.0,
        "max_near_dte": 15,
    },
    "BANKNIFTY": {
        "strike_range_pct": 4.0,
        "max_strike_diff_pct": 2.0,
        "major_step": 500,
        "min_near_tvol": 1000,
        "min_far_tvol": 150,
        "min_near_oi": 5000,
        "min_far_oi": 1000,
        "min_debit": 80.0,
        "max_debit_ratio": 0.78,
        "max_vt_days": 10.0,
        "max_near_dte": 15,
    },
}


# ==============================================================================
# 2. DATABASE CONNECTIONS (READ-ONLY)
# ==============================================================================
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


def get_stockdata_conn():
    env = load_env(TRADE_ENV) or load_env(WEB_ENV)
    if not env:
        raise FileNotFoundError(f"Missing both {TRADE_ENV} and {WEB_ENV}")
    return mysql.connector.connect(
        host=env.get("FO_DB_HOST", env.get("DB_HOST", "localhost")),
        port=int(env.get("FO_DB_PORT", env.get("DB_PORT", 3306))),
        user=env.get("FO_DB_USER", env.get("DB_USER")),
        password=env.get("FO_DB_PASS", env.get("DB_PASS")),
        database=env.get("FO_DB_NAME", "stockdata"),
        use_pure=True,
    )


def get_rcstock_conn():
    env = load_env(MARKET_ENV)
    if not env:
        raise FileNotFoundError(f"Missing {MARKET_ENV}")
    return mysql.connector.connect(
        host=env.get("DB_HOST", "localhost"),
        port=int(env.get("DB_PORT", 3306)),
        user=env.get("DB_USER"),
        password=env.get("DB_PASS"),
        database=env.get("DB_NAME", "rcstock"),
        use_pure=True,
    )


def get_latest_fo_date(cn_fo, symbol: str) -> str:
    cur = cn_fo.cursor()
    cur.execute("SELECT MAX(dt) FROM tblfo WHERE sym = %s", (symbol,))
    row = cur.fetchone()
    cur.close()
    if not row or not row[0]:
        raise RuntimeError(f"No data found in stockdata.tblfo for symbol {symbol}")
    return str(row[0])


# ==============================================================================
# 3. CASH MARKET REGIME ANALYZER (DAILY & WEEKLY ADX + BOLLINGER BANDS)
# ==============================================================================
def compute_adx_bb(df: pd.DataFrame, adx_period: int = 14, bb_period: int = 20, bb_std: float = 2.0) -> pd.DataFrame:
    """Computes Wilder's ADX(14) (+DI, -DI, ADX) and Bollinger Bands(20, 2) on OHLC bars."""
    d = df.copy()
    for col in ["open", "high", "low", "close"]:
        d[col] = d[col].astype(float)

    # --- Bollinger Bands (20, 2) ---
    d["bb_mid"] = d["close"].rolling(bb_period).mean()
    d["bb_sd"] = d["close"].rolling(bb_period).std(ddof=0)
    d["bb_upper"] = d["bb_mid"] + bb_std * d["bb_sd"]
    d["bb_lower"] = d["bb_mid"] - bb_std * d["bb_sd"]
    d["bb_width_pct"] = ((d["bb_upper"] - d["bb_lower"]) / d["bb_mid"]) * 100.0
    d["bb_pct_b"] = (d["close"] - d["bb_lower"]) / (d["bb_upper"] - d["bb_lower"])
    # Rolling 120-bar percentile of BB Width to detect volatility squeezes
    d["bb_width_pctile"] = d["bb_width_pct"].rolling(120, min_periods=30).apply(
        lambda x: pd.Series(x).rank(pct=True).iloc[-1] * 100.0, raw=False
    )

    # --- Wilder's ADX(14) ---
    prev_close = d["close"].shift(1)
    tr1 = d["high"] - d["low"]
    tr2 = (d["high"] - prev_close).abs()
    tr3 = (d["low"] - prev_close).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)

    up_move = d["high"] - d["high"].shift(1)
    down_move = d["low"].shift(1) - d["low"]

    plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0.0)
    minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0.0)

    alpha = 1.0 / adx_period
    atr = pd.Series(tr, index=d.index).ewm(alpha=alpha, adjust=False).mean()
    plus_di = 100.0 * pd.Series(plus_dm, index=d.index).ewm(alpha=alpha, adjust=False).mean() / atr
    minus_di = 100.0 * pd.Series(minus_dm, index=d.index).ewm(alpha=alpha, adjust=False).mean() / atr

    dx = 100.0 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)
    adx = dx.ewm(alpha=alpha, adjust=False).mean()

    d["plus_di"] = plus_di
    d["minus_di"] = minus_di
    d["adx"] = adx
    d["atr14"] = atr
    d["atr_pct"] = (atr / d["close"]) * 100.0
    return d


def analyze_cash_regime(cn_rc, fo_symbol: str, as_of_date: str) -> dict:
    """Reads daily and last-completed weekly bars <= as_of_date from rcstock and classifies regime."""
    cash_sym = FO_TO_CASH_INDEX.get(fo_symbol, fo_symbol)
    cur = cn_rc.cursor()
    cur.execute(
        "SELECT security_id, symbol, name FROM security WHERE symbol = %s AND active = 1 LIMIT 1",
        (cash_sym,),
    )
    row = cur.fetchone()
    cur.close()
    if not row:
        return {"error": f"Symbol {cash_sym} not found in rcstock.security"}

    sec_id, _, sec_name = row
    d_obj = dt.date.fromisoformat(as_of_date)

    # 1. Daily bars <= as_of_date (last ~260 trading days for 120-bar BB percentile + Wilder warmup)
    start_daily = (d_obj - dt.timedelta(days=420)).isoformat()
    sql_d = """
        SELECT p.trade_date, p.open, p.high, p.low, p.close, i.sma20, i.sma50, i.rsi14
        FROM price_daily p
        LEFT JOIN indicator_daily i ON i.security_id = p.security_id AND i.trade_date = p.trade_date
        WHERE p.security_id = %s AND p.trade_date >= %s AND p.trade_date <= %s
        ORDER BY p.trade_date
    """
    df_d = pd.read_sql(sql_d, cn_rc, params=[sec_id, start_daily, as_of_date])

    # 2. Last completed weekly bars: week_start < Monday of as_of_date's week (no look-ahead)
    monday_of_d = d_obj - dt.timedelta(days=d_obj.weekday())
    start_weekly = (monday_of_d - dt.timedelta(weeks=150)).isoformat()
    sql_w = """
        SELECT p.week_start, p.open, p.high, p.low, p.close, i.sma20, i.sma50, i.rsi14
        FROM price_weekly p
        LEFT JOIN indicator_weekly i ON i.security_id = p.security_id AND i.week_start = p.week_start
        WHERE p.security_id = %s AND p.week_start >= %s AND p.week_start < %s
        ORDER BY p.week_start
    """
    df_w = pd.read_sql(sql_w, cn_rc, params=[sec_id, start_weekly, monday_of_d.isoformat()])

    if len(df_d) < 30 or len(df_w) < 30:
        return {"error": f"Insufficient cash history for {cash_sym} as of {as_of_date}"}

    ind_d = compute_adx_bb(df_d)
    ind_w = compute_adx_bb(df_w)

    last_d = ind_d.iloc[-1]
    prev_d = ind_d.iloc[-4]  # 3 sessions ago to gauge ADX slope
    last_w = ind_w.iloc[-1]

    d_adx = float(last_d["adx"])
    d_adx_slope = d_adx - float(prev_d["adx"])
    d_pdi = float(last_d["plus_di"])
    d_mdi = float(last_d["minus_di"])
    d_bb_w = float(last_d["bb_width_pct"])
    d_bb_pctile = float(last_d["bb_width_pctile"]) if not np.isnan(last_d["bb_width_pctile"]) else 50.0
    d_pct_b = float(last_d["bb_pct_b"])

    w_adx = float(last_w["adx"])
    w_pdi = float(last_w["plus_di"])
    w_mdi = float(last_w["minus_di"])
    w_bb_w = float(last_w["bb_width_pct"])
    w_bb_pctile = float(last_w["bb_width_pctile"]) if not np.isnan(last_w["bb_width_pctile"]) else 50.0

    # Classify Regime & Recommended Spread Playbook
    is_squeeze = (d_bb_pctile <= 20.0)
    is_volatile_expansion = (d_bb_pctile >= 80.0)
    d_direction = "BULLISH" if d_pdi > d_mdi else "BEARISH"
    w_direction = "BULLISH" if w_pdi > w_mdi else "BEARISH"

    if d_adx >= 25.0 and d_adx_slope > 0:
        regime = f"STRONG {d_direction} TREND (ADX {d_adx:.1f} rising)"
        if d_direction == "BULLISH":
            rec_spread = "Bullish Call Diagonal (Sell higher OTM CE / Buy ATM CE) or OTM Put Horizontal"
            bias = "BULLISH"
        else:
            rec_spread = "Bearish Put Diagonal (Sell lower OTM PE / Buy ATM PE) or OTM Call Horizontal"
            bias = "BEARISH"
    elif is_squeeze and d_adx < 22.0:
        regime = f"BOLLINGER SQUEEZE / BREAKOUT WATCH (BB Width {d_bb_pctile:.0f}th pctile, ADX {d_adx:.1f})"
        rec_spread = f"{w_direction.title()} Diagonal (align with Weekly {w_direction} DI) or wait for breakout"
        bias = w_direction
    elif d_adx < 22.0 and not is_volatile_expansion:
        regime = f"RANGE-BOUND / LOW VOLATILITY (ADX {d_adx:.1f}, BB Width {d_bb_pctile:.0f}th pctile)"
        rec_spread = "ATM / Slightly OTM Horizontal Calendar (harvest max theta decay in flat range)"
        bias = "NEUTRAL"
    else:
        regime = f"MODERATE {d_direction} / ELEVATED VOL (ADX {d_adx:.1f}, BB Width {d_bb_pctile:.0f}th pctile)"
        rec_spread = f"{d_direction.title()} Diagonal or Wider-Tent Double Calendar (manage Vega risk)"
        bias = d_direction

    return {
        "cash_symbol": cash_sym,
        "daily_date": str(last_d["trade_date"]),
        "cash_close": float(last_d["close"]),
        "d_adx": d_adx,
        "d_adx_slope": d_adx_slope,
        "d_plus_di": d_pdi,
        "d_minus_di": d_mdi,
        "d_bb_lower": float(last_d["bb_lower"]),
        "d_bb_mid": float(last_d["bb_mid"]),
        "d_bb_upper": float(last_d["bb_upper"]),
        "d_bb_width_pct": d_bb_w,
        "d_bb_pctile": d_bb_pctile,
        "d_pct_b": d_pct_b,
        "d_atr_pct": float(last_d["atr_pct"]),
        "d_rsi14": float(last_d["rsi14"]) if pd.notna(last_d["rsi14"]) else np.nan,
        "weekly_date": str(last_w["week_start"]),
        "w_adx": w_adx,
        "w_plus_di": w_pdi,
        "w_minus_di": w_mdi,
        "w_bb_width_pct": w_bb_w,
        "w_bb_pctile": w_bb_pctile,
        "w_rsi14": float(last_w["rsi14"]) if pd.notna(last_w["rsi14"]) else np.nan,
        "regime": regime,
        "bias": bias,
        "rec_spread": rec_spread,
    }


# ==============================================================================
# 4. F&O DATA LOADER & BLACK-SCHOLES ENGINE
# ==============================================================================
def load_symbol_options(cn_fo, symbol: str, as_of_date: str) -> tuple[pd.DataFrame, set]:
    sql = """
        SELECT dt, sym, opt, expdt, stk, cls, stlcls, oi, tvol, cash, lot
        FROM tblfo
        WHERE dt = %s AND sym = %s AND expdt >= %s
        ORDER BY expdt, opt, stk
    """
    df = pd.read_sql(sql, cn_fo, params=[as_of_date, symbol, as_of_date])
    if df.empty:
        raise RuntimeError(f"Empty F&O chain for {symbol} on {as_of_date}")

    for col in ["stk", "cls", "stlcls", "oi", "tvol", "cash", "lot"]:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)

    d_obj = dt.date.fromisoformat(as_of_date)
    df["expdt_dt"] = pd.to_datetime(df["expdt"]).dt.date
    df["dte"] = (df["expdt_dt"] - d_obj).apply(lambda d: d.days)

    monthly_exps = set(df[df["opt"] == "XX"]["expdt_dt"].unique())

    opts = df[
        (df["opt"].isin(["CE", "PE"])) &
        (df["dte"] >= 2) &
        (df["cls"] > 1.0) &
        (df["tvol"] > 0)
    ].copy()
    opts["price"] = opts["cls"]
    return opts, monthly_exps


def bs_price(S: float, K: float, T: float, r: float, sigma: float, opt_type: str) -> float:
    if T <= 0 or sigma <= 0:
        return max(0.0, S - K) if opt_type == "CE" else max(0.0, K - S)
    d1 = (np.log(S / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * np.sqrt(T))
    d2 = d1 - sigma * np.sqrt(T)
    if opt_type == "CE":
        return S * norm.cdf(d1) - K * np.exp(-r * T) * norm.cdf(d2)
    return K * np.exp(-r * T) * norm.cdf(-d2) - S * norm.cdf(-d1)


def solve_iv(price: float, S: float, K: float, T: float, r: float, opt_type: str) -> float:
    intrinsic = max(0.0, S - K) if opt_type == "CE" else max(0.0, K - S)
    if price <= intrinsic + 0.05 or T <= 0:
        return np.nan
    try:
        return brentq(lambda sig: bs_price(S, K, T, r, sig, opt_type) - price, 0.01, 3.0)
    except Exception:
        return np.nan


def compute_greeks(S: float, K: float, T: float, r: float, sigma: float, opt_type: str) -> dict:
    if np.isnan(sigma) or T <= 0:
        return {"iv": np.nan, "delta": np.nan, "theta": 0.0, "vega": 0.0}
    d1 = (np.log(S / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * np.sqrt(T))
    d2 = d1 - sigma * np.sqrt(T)
    pdf_d1 = norm.pdf(d1)

    if opt_type == "CE":
        delta = norm.cdf(d1)
        theta = (-(S * pdf_d1 * sigma) / (2 * np.sqrt(T)) - r * K * np.exp(-r * T) * norm.cdf(d2)) / 365.0
    else:
        delta = norm.cdf(d1) - 1.0
        theta = (-(S * pdf_d1 * sigma) / (2 * np.sqrt(T)) + r * K * np.exp(-r * T) * norm.cdf(-d2)) / 365.0

    vega = (S * pdf_d1 * np.sqrt(T)) / 100.0
    return {"iv": sigma, "delta": delta, "theta": theta, "vega": vega}


def estimate_breakevens(
    k_near: float, k_far: float, rem_T: float, far_iv: float, net_debit: float, opt_type: str
) -> tuple[str, float]:
    def pnl_at_near_exp(S_exp: float) -> float:
        near_payoff = max(0.0, S_exp - k_near) if opt_type == "CE" else max(0.0, k_near - S_exp)
        far_val = bs_price(S_exp, k_far, rem_T, RISK_FREE_RATE, far_iv, opt_type)
        return (far_val - near_payoff) - net_debit

    peak_pnl = pnl_at_near_exp(k_near)
    if peak_pnl <= 0:
        return "N/A", round(peak_pnl, 1)

    try:
        low_be = brentq(pnl_at_near_exp, k_near * 0.80, k_near)
    except Exception:
        low_be = np.nan

    try:
        high_be = brentq(pnl_at_near_exp, k_near, k_near * 1.20)
    except Exception:
        high_be = np.nan

    be_str = f"{int(round(low_be)) if not np.isnan(low_be) else '?'}-{int(round(high_be)) if not np.isnan(high_be) else '?'}"
    return be_str, round(peak_pnl, 1)


# ==============================================================================
# 5. REGIME-AWARE CALENDAR & DIAGONAL COMBINATION ENGINE
# ==============================================================================
def find_best_calendars(
    opts_df: pd.DataFrame,
    monthly_exps: set,
    spot: float,
    lot: int,
    opt_type: str,
    cfg: dict,
    regime_info: dict,
    mode: str = "ALL",
    major_strikes_only: bool = False,
) -> pd.DataFrame:
    strike_range_pct = cfg["strike_range_pct"]
    sub = opts_df[
        (opts_df["opt"] == opt_type) &
        (opts_df["stk"] >= spot * (1.0 - strike_range_pct / 100.0)) &
        (opts_df["stk"] <= spot * (1.0 + strike_range_pct / 100.0)) &
        (opts_df["oi"] >= cfg["min_far_oi"]) &
        (opts_df["tvol"] >= cfg["min_far_tvol"])
    ].copy()

    if major_strikes_only:
        sub = sub[sub["stk"] % cfg["major_step"] == 0].copy()

    if sub.empty:
        return pd.DataFrame()

    greeks_rows = []
    for _, r in sub.iterrows():
        T = r["dte"] / 365.0
        iv = solve_iv(r["price"], spot, r["stk"], T, RISK_FREE_RATE, opt_type)
        g = compute_greeks(spot, r["stk"], T, RISK_FREE_RATE, iv, opt_type)
        greeks_rows.append(g)

    sub = pd.concat([sub.reset_index(drop=True), pd.DataFrame(greeks_rows)], axis=1)
    sub = sub.dropna(subset=["iv", "delta"]).reset_index(drop=True)

    sub["abs_delta"] = sub["delta"].abs()
    sub = sub[(sub["abs_delta"] >= cfg["min_delta"]) & (sub["abs_delta"] <= cfg["max_delta"])].reset_index(drop=True)

    expiries = sorted(sub["expdt_dt"].unique())
    if len(expiries) < 2:
        return pd.DataFrame()

    by_exp = {exp: grp.to_dict("records") for exp, grp in sub.groupby("expdt_dt")}
    bias = regime_info.get("bias", "NEUTRAL")

    deals = []
    for near_exp, far_exp in itertools.combinations(expiries, 2):
        near_list = [
            x for x in by_exp[near_exp]
            if x["dte"] <= cfg["max_near_dte"]
            and x["tvol"] >= cfg["min_near_tvol"]
            and x["oi"] >= cfg["min_near_oi"]
        ]
        far_list = [
            x for x in by_exp[far_exp]
            if x["tvol"] >= cfg["min_far_tvol"]
            and x["oi"] >= cfg["min_far_oi"]
        ]

        if not near_list or not far_list:
            continue

        near_tag = "M" if near_exp in monthly_exps else "W"
        far_tag = "M" if far_exp in monthly_exps else "W"
        pair_type = f"{near_tag}->{far_tag}"

        for n_leg, f_leg in itertools.product(near_list, far_list):
            k_near = n_leg["stk"]
            k_far = f_leg["stk"]
            strike_diff = k_near - k_far
            abs_diff_pct = abs(strike_diff) / spot * 100.0

            is_horizontal = (k_near == k_far)
            if mode == "HORIZONTAL" and not is_horizontal:
                continue
            if mode == "DIAGONAL" and is_horizontal:
                continue

            if not is_horizontal:
                if abs_diff_pct > cfg["max_strike_diff_pct"]:
                    continue
                if opt_type == "CE" and k_near < k_far:
                    continue
                if opt_type == "PE" and k_near > k_far:
                    continue

            net_debit = f_leg["price"] - n_leg["price"]
            if net_debit < cfg["min_debit"]:
                continue

            debit_ratio = net_debit / f_leg["price"]
            if debit_ratio > cfg["max_debit_ratio"]:
                continue

            net_theta = f_leg["theta"] - n_leg["theta"]
            net_vega = f_leg["vega"] - n_leg["vega"]
            net_delta = f_leg["delta"] - n_leg["delta"]
            if net_theta <= 0:
                continue

            vt_days = (net_vega / net_theta) if net_vega > 0 else 0.0
            if vt_days > cfg["max_vt_days"]:
                continue

            iv_skew = (n_leg["iv"] - f_leg["iv"]) * 100.0
            theta_yield_pct = (net_theta / net_debit) * 100.0

            rem_T = max(1, int(f_leg["dte"] - n_leg["dte"])) / 365.0
            be_range, est_max_profit = estimate_breakevens(
                k_near, k_far, rem_T, f_leg["iv"], net_debit, opt_type
            )
            max_roi_pct = (est_max_profit / net_debit) * 100.0 if net_debit > 0 else 0.0

            diag_cushion = (k_near - k_far) if opt_type == "CE" else (k_far - k_near)
            structure = "Horizontal" if is_horizontal else f"Diagonal ({int(diag_cushion)}pt)"

            # Regime alignment bonus: rewards structures matching Daily/Weekly ADX + BB status
            regime_bonus = 0.0
            if bias == "NEUTRAL" and is_horizontal and abs(k_near - spot) / spot <= 0.012:
                regime_bonus = 8.0
            elif bias == "BULLISH" and not is_horizontal and opt_type == "CE":
                regime_bonus = 8.0
            elif bias == "BEARISH" and not is_horizontal and opt_type == "PE":
                regime_bonus = 8.0

            major_bonus = 4.0 if (k_near % cfg["major_step"] == 0 and k_far % cfg["major_step"] == 0) else 0.0

            score = (
                (iv_skew * 3.5)
                + (theta_yield_pct * 12.0)
                + ((cfg["max_vt_days"] - vt_days) * 2.5)
                + ((1.0 - debit_ratio) * 20.0)
                + major_bonus
                + regime_bonus
            )

            deals.append({
                "Type": opt_type,
                "Structure": structure,
                "Pair": pair_type,
                "Near_Exp": f"{near_exp} ({int(n_leg['dte'])}d)",
                "Far_Exp": f"{far_exp} ({int(f_leg['dte'])}d)",
                "Sell_Near_K": int(k_near),
                "Buy_Far_K": int(k_far),
                "Near_Vol/OI": f"{int(n_leg['tvol'])}/{int(n_leg['oi'])}",
                "Far_Vol/OI": f"{int(f_leg['tvol'])}/{int(f_leg['oi'])}",
                "Net_Debit": round(net_debit, 2),
                "Capital_Rs": round(net_debit * lot, 0),
                "Est_Max_ROI%": round(max_roi_pct, 1),
                "BE_Range": be_range,
                "IV_Skew_%": round(iv_skew, 2),
                "Net_Delta": round(net_delta, 3),
                "Net_Theta": round(net_theta, 2),
                "Theta_Yld_%": round(theta_yield_pct, 2),
                "VT_Days": round(vt_days, 1),
                "Score": round(score, 2),
            })

    if not deals:
        return pd.DataFrame()

    return pd.DataFrame(deals).sort_values("Score", ascending=False).reset_index(drop=True)


# ==============================================================================
# 6. CLI ENTRYPOINT
# ==============================================================================
def main():
    parser = argparse.ArgumentParser(
        description="Regime-Aware Calendar & Diagonal Scanner for NIFTY & BANKNIFTY."
    )
    parser.add_argument("symbol", type=str, nargs="?", default="NIFTY",
                        choices=["NIFTY", "BANKNIFTY"],
                        help="Index symbol: NIFTY or BANKNIFTY (default: NIFTY)")
    parser.add_argument("--date", type=str, default=None, help="Trade date YYYY-MM-DD (default: latest in tblfo)")
    parser.add_argument("--mode", type=str, choices=["ALL", "HORIZONTAL", "DIAGONAL"], default="ALL",
                        help="HORIZONTAL (same strike), DIAGONAL (shifted strike), or ALL (default)")
    parser.add_argument("--major-strikes-only", action="store_true",
                        help="Restrict to major strikes only (100pt for NIFTY, 500pt for BANKNIFTY)")
    parser.add_argument("--max-near-dte", type=int, default=None, help="Max DTE for short near leg (default: 15)")
    parser.add_argument("--strike-range-pct", type=float, default=None, help="Scan strikes within +/- X%% of Spot")
    parser.add_argument("--min-delta", type=float, default=0.18, help="Min |Delta| per leg (default: 0.18)")
    parser.add_argument("--max-delta", type=float, default=0.68, help="Max |Delta| per leg (default: 0.68)")
    args = parser.parse_args()

    sym = args.symbol.strip().upper()
    cfg = INDEX_PROFILES[sym].copy()
    cfg["min_delta"] = args.min_delta
    cfg["max_delta"] = args.max_delta
    if args.max_near_dte is not None:
        cfg["max_near_dte"] = args.max_near_dte
    if args.strike_range_pct is not None:
        cfg["strike_range_pct"] = args.strike_range_pct

    cn_fo = get_stockdata_conn()
    try:
        as_of_date = args.date if args.date else get_latest_fo_date(cn_fo, sym)
        opts_df, monthly_exps = load_symbol_options(cn_fo, sym, as_of_date)
    finally:
        cn_fo.close()

    cn_rc = get_rcstock_conn()
    try:
        regime_info = analyze_cash_regime(cn_rc, sym, as_of_date)
    finally:
        cn_rc.close()

    spot = opts_df["cash"].max()
    lot = int(opts_df["lot"].max())
    all_exps = sorted(opts_df["expdt_dt"].unique())

    print("\n" + "=" * 134)
    print(f"REGIME-AWARE INDEX CALENDAR SCANNER ({sym}) | DATE: {as_of_date} | SPOT: {spot:.2f} | LOT: {lot}")
    print("=" * 134)

    if "error" in regime_info:
        print(f"[Cash Regime Warning]: {regime_info['error']}")
    else:
        print(
            f"[DAILY ({regime_info['daily_date']}) | Close: {regime_info['cash_close']:.2f}] "
            f"ADX(14): {regime_info['d_adx']:.1f} ({regime_info['d_adx_slope']:+.1f}) | "
            f"+DI/-DI: {regime_info['d_plus_di']:.1f}/{regime_info['d_minus_di']:.1f} | "
            f"RSI(14): {regime_info['d_rsi14']:.1f} | ATR: {regime_info['d_atr_pct']:.2f}%"
        )
        print(
            f"[DAILY BB(20,2)] Lower: {regime_info['d_bb_lower']:.1f} | Mid: {regime_info['d_bb_mid']:.1f} | "
            f"Upper: {regime_info['d_bb_upper']:.1f} | %B: {regime_info['d_pct_b']:.2f} | "
            f"Width: {regime_info['d_bb_width_pct']:.2f}% ({regime_info['d_bb_pctile']:.0f}th pctile)"
        )
        print(
            f"[WEEKLY Completed ({regime_info['weekly_date']})] "
            f"ADX(14): {regime_info['w_adx']:.1f} (+DI {regime_info['w_plus_di']:.1f} / -DI {regime_info['w_minus_di']:.1f}) | "
            f"BB Width: {regime_info['w_bb_width_pct']:.2f}% ({regime_info['w_bb_pctile']:.0f}th pctile) | "
            f"RSI(14): {regime_info['w_rsi14']:.1f}"
        )
        print(f">>> MARKET REGIME   : {regime_info['regime']}")
        print(f">>> SUGGESTED SETUP : {regime_info['rec_spread']}")

    print("-" * 134)
    print(f"Available Liquid Expiries ({len(all_exps)}): " + ", ".join(
        f"{e}({'M' if e in monthly_exps else 'W'})" for e in all_exps
    ))
    print("=" * 134)

    top_calls = find_best_calendars(
        opts_df, monthly_exps, spot, lot, "CE", cfg, regime_info,
        mode=args.mode, major_strikes_only=args.major_strikes_only
    )
    top_puts = find_best_calendars(
        opts_df, monthly_exps, spot, lot, "PE", cfg, regime_info,
        mode=args.mode, major_strikes_only=args.major_strikes_only
    )

    display_cols = [
        "Structure", "Pair", "Near_Exp", "Far_Exp", "Sell_Near_K", "Buy_Far_K",
        "Near_Vol/OI", "Far_Vol/OI", "Net_Debit", "Capital_Rs", "Est_Max_ROI%",
        "BE_Range", "IV_Skew_%", "Net_Theta", "Theta_Yld_%", "VT_Days", "Score"
    ]

    print(f"\n>>> TOP 10 {sym} CALL CALENDAR / DIAGONAL DEALS <<<")
    if top_calls.empty:
        print("No Call calendar combinations matched the current filters.")
    else:
        print(top_calls[display_cols].head(10).to_string(index=False))

    print(f"\n>>> TOP 10 {sym} PUT CALENDAR / DIAGONAL DEALS <<<")
    if top_puts.empty:
        print("No Put calendar combinations matched the current filters.")
    else:
        print(top_puts[display_cols].head(10).to_string(index=False))

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    if not top_calls.empty:
        call_csv = os.path.join(OUTPUT_DIR, f"cal_calls_{sym}_{as_of_date}.csv")
        top_calls.head(25).to_csv(call_csv, index=False)
        print(f"\nSaved Top Call Deals CSV : {call_csv}")
    if not top_puts.empty:
        put_csv = os.path.join(OUTPUT_DIR, f"cal_puts_{sym}_{as_of_date}.csv")
        top_puts.head(25).to_csv(put_csv, index=False)
        print(f"Saved Top Put Deals CSV  : {put_csv}")


if __name__ == "__main__":
    main()