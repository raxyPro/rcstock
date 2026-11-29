"""fotrade.py - Best F&O Deal Finder for a given symbol based on saved trend analysis CSV
and EOD option/futures chain in stockdata.tblfo.
Read-only SELECT against stockdata (trade/.env or web/.env).
"""
import os
import argparse
import datetime as dt
import numpy as np
import pandas as pd
from scipy.stats import norm
from scipy.optimize import brentq
import mysql.connector

# ==============================================================================
# 1. DEFAULT CONFIGURABLE PARAMETERS (Override via CLI args)
# ==============================================================================
BASE_DIR = r"C:\Users\Hp\Dropbox\AppDev\rcstock"
DEFAULT_TREND_CSV = os.path.join(BASE_DIR, "gemini", "output", "fno_trend", "fno_trends_2026-11-19.csv")
TRADE_ENV = os.path.join(BASE_DIR, "trade", ".env")
WEB_ENV = os.path.join(BASE_DIR, "web", ".env")
OUTPUT_DIR = os.path.join(BASE_DIR, "gemini", "output", "fotrade")

RISK_FREE_RATE = 0.0675
MIN_TVOL = 10          # Minimum contracts traded for liquidity
MIN_OI = 50            # Minimum Open Interest


# ==============================================================================
# 2. DATABASE & ENV HELPERS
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
        use_pure=True
    )


def load_fo_chain(cn_fo, symbol: str, as_of_date: str) -> pd.DataFrame:
    """Loads all Futures (XX) and Options (CE/PE) for symbol on as_of_date from tblfo."""
    sql = """
        SELECT dt, sym, opt, expdt, stk, opn, hgh, low, cls, lst, stlcls, oi, chg_oi, tvol, cash, lot
        FROM tblfo
        WHERE dt = %s AND sym = %s AND expdt >= %s
        ORDER BY expdt, opt, stk
    """
    df = pd.read_sql(sql, cn_fo, params=[as_of_date, symbol, as_of_date])
    if df.empty:
        raise RuntimeError(f"No F&O rows found in stockdata.tblfo for {symbol} on {as_of_date}")

    num_cols = ["stk", "opn", "hgh", "low", "cls", "lst", "stlcls", "oi", "chg_oi", "tvol", "cash", "lot"]
    for col in num_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)

    d_obj = dt.date.fromisoformat(as_of_date)
    df["expdt_dt"] = pd.to_datetime(df["expdt"]).dt.date
    df["dte"] = (df["expdt_dt"] - d_obj).apply(lambda d: d.days)
    # Use official NSE close (cls); fallback to settlement price if zero
    df["price"] = np.where(df["cls"] > 0, df["cls"], df["stlcls"])
    return df


# ==============================================================================
# 3. BLACK-SCHOLES IV, GREEKS & PROBABILITY OF PROFIT (PoP)
# ==============================================================================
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


def pop_above(S: float, level: float, T: float, r: float, sigma: float) -> float:
    if np.isnan(sigma) or sigma <= 0 or T <= 0 or level <= 0:
        return 0.0
    d2 = (np.log(S / level) + (r - 0.5 * sigma ** 2) * T) / (sigma * np.sqrt(T))
    return round(norm.cdf(d2) * 100.0, 1)


def pop_below(S: float, level: float, T: float, r: float, sigma: float) -> float:
    return round(100.0 - pop_above(S, level, T, r, sigma), 1)


def enrich_options(opt_df: pd.DataFrame, spot: float) -> pd.DataFrame:
    rows = []
    for _, r in opt_df.iterrows():
        T = max(r["dte"], 1) / 365.0
        iv = solve_iv(r["price"], spot, r["stk"], T, RISK_FREE_RATE, r["opt"])
        g = compute_greeks(spot, r["stk"], T, RISK_FREE_RATE, iv, r["opt"])
        rows.append(g)
    return pd.concat([opt_df.reset_index(drop=True), pd.DataFrame(rows)], axis=1)


# ==============================================================================
# 4. STRATEGY BUILDERS (LONG / BULLISH & SHORT / BEARISH)
# ==============================================================================
def evaluate_bullish_strategies(fo_df: pd.DataFrame, spot: float, trend_row: pd.Series, lot: int) -> list:
    deals = []
    rsi = float(trend_row["RSI14"]) if pd.notna(trend_row["RSI14"]) else 50.0
    trend_label = trend_row["Daily_Trend"]

    # Monthly expiries (those having futures rows opt='XX')
    fut_df = fo_df[(fo_df["opt"] == "XX") & (fo_df["dte"] >= 7)].sort_values("expdt_dt")
    if fut_df.empty:
        return deals

    near_exp = fut_df["expdt_dt"].iloc[0]
    far_exp = fut_df["expdt_dt"].iloc[1] if len(fut_df) > 1 else None
    near_fut = fut_df.iloc[0]
    near_dte = int(near_fut["dte"])
    T_near = near_dte / 365.0

    opts_near = enrich_options(
        fo_df[(fo_df["expdt_dt"] == near_exp) & (fo_df["opt"].isin(["CE", "PE"])) &
              (fo_df["price"] > 0.5) & (fo_df["oi"] >= MIN_OI)],
        spot
    )
    ce_near = opts_near[(opts_near["opt"] == "CE") & (opts_near["tvol"] >= MIN_TVOL)].dropna(subset=["iv", "delta"])
    pe_near = opts_near[(opts_near["opt"] == "PE") & (opts_near["tvol"] >= MIN_TVOL)].dropna(subset=["iv", "delta"])

    # OI Walls
    otm_ce = ce_near[ce_near["stk"] >= spot]
    call_wall = otm_ce.loc[otm_ce["oi"].idxmax(), "stk"] if not otm_ce.empty else spot * 1.05
    otm_pe = pe_near[pe_near["stk"] <= spot]
    put_wall = otm_pe.loc[otm_pe["oi"].idxmax(), "stk"] if not otm_pe.empty else spot * 0.95

    # --------------------------------------------------------------------------
    # 1. BULL CALL SPREAD (Buy ATM/Slightly ITM CE + Sell OTM CE)
    # --------------------------------------------------------------------------
    best_bcs = None
    longs = ce_near[(ce_near["delta"] >= 0.48) & (ce_near["delta"] <= 0.68)]
    shorts = ce_near[(ce_near["delta"] >= 0.18) & (ce_near["delta"] <= 0.38)]
    for _, L in longs.iterrows():
        for _, S_leg in shorts.iterrows():
            if S_leg["stk"] <= L["stk"]:
                continue
            width = S_leg["stk"] - L["stk"]
            debit = L["price"] - S_leg["price"]
            if debit <= 0 or debit >= width * 0.55:
                continue
            max_prof = width - debit
            rr = max_prof / debit
            be = L["stk"] + debit
            pop = pop_above(spot, be, T_near, RISK_FREE_RATE, L["iv"])
            net_delta = L["delta"] - S_leg["delta"]
            net_theta = L["theta"] - S_leg["theta"]
            # Bonus if short call sits at/below Call OI wall
            wall_bonus = 5.0 if S_leg["stk"] <= call_wall else 0.0
            score = (rr * 22.0) + (pop * 0.65) + (net_delta * 25.0) + wall_bonus
            if best_bcs is None or score > best_bcs["Score"]:
                best_bcs = {
                    "Strategy": "1. Bull Call Spread",
                    "Expiry": str(near_exp),
                    "DTE": near_dte,
                    "Legs": f"BUY {int(L['stk'])} CE @{L['price']:.1f} | SELL {int(S_leg['stk'])} CE @{S_leg['price']:.1f}",
                    "Net_Cost_Credit": f"Debit {debit:.2f} (Rs {debit*lot:,.0f})",
                    "Max_Risk_Rs": round(debit * lot, 0),
                    "Max_Reward_Rs": round(max_prof * lot, 0),
                    "RR_Ratio": f"1:{rr:.2f}",
                    "Breakeven": round(be, 2),
                    "PoP_%": pop,
                    "Net_Delta": round(net_delta, 3),
                    "Net_Theta": round(net_theta, 2),
                    "Suitability_Note": f"Best all-round breakout spread; Call OI wall at {int(call_wall)}",
                    "Score": round(score, 2)
                }
    if best_bcs:
        deals.append(best_bcs)

    # --------------------------------------------------------------------------
    # 2. BULL PUT SPREAD (Credit Spread: Sell ATM/OTM PE + Buy Lower OTM PE)
    # --------------------------------------------------------------------------
    best_bps = None
    short_pes = pe_near[(pe_near["delta"] >= -0.45) & (pe_near["delta"] <= -0.25)]
    long_pes = pe_near[(pe_near["delta"] >= -0.24) & (pe_near["delta"] <= -0.08)]
    for _, S_leg in short_pes.iterrows():
        for _, L in long_pes.iterrows():
            if L["stk"] >= S_leg["stk"]:
                continue
            width = S_leg["stk"] - L["stk"]
            credit = S_leg["price"] - L["price"]
            if credit <= 0 or credit < width * 0.22:
                continue
            max_risk = width - credit
            rr = credit / max_risk
            be = S_leg["stk"] - credit
            pop = pop_above(spot, be, T_near, RISK_FREE_RATE, S_leg["iv"])
            net_delta = (-S_leg["delta"]) - (-L["delta"])  # Positive delta
            net_theta = (-S_leg["theta"]) + L["theta"]     # Positive theta
            rsi_bonus = 6.0 if rsi > 62 else 0.0           # Preferred when extended/high IV
            score = (rr * 30.0) + (pop * 0.70) + (net_theta * 2.0) + rsi_bonus
            if best_bps is None or score > best_bps["Score"]:
                best_bps = {
                    "Strategy": "2. Bull Put Spread (Credit)",
                    "Expiry": str(near_exp),
                    "DTE": near_dte,
                    "Legs": f"SELL {int(S_leg['stk'])} PE @{S_leg['price']:.1f} | BUY {int(L['stk'])} PE @{L['price']:.1f}",
                    "Net_Cost_Credit": f"Credit {credit:.2f} (Rs {credit*lot:,.0f})",
                    "Max_Risk_Rs": round(max_risk * lot, 0),
                    "Max_Reward_Rs": round(credit * lot, 0),
                    "RR_Ratio": f"1:{rr:.2f}",
                    "Breakeven": round(be, 2),
                    "PoP_%": pop,
                    "Net_Delta": round(net_delta, 3),
                    "Net_Theta": round(net_theta, 2),
                    "Suitability_Note": f"High PoP theta earner; Put OI support at {int(put_wall)}",
                    "Score": round(score, 2)
                }
    if best_bps:
        deals.append(best_bps)

    # --------------------------------------------------------------------------
    # 3. LONG CALL CALENDAR (Buy Far CE + Sell Near CE at ATM / Target Strike)
    # --------------------------------------------------------------------------
    if far_exp is not None:
        far_fut = fut_df.iloc[1]
        far_dte = int(far_fut["dte"])
        T_far = far_dte / 365.0
        opts_far = enrich_options(
            fo_df[(fo_df["expdt_dt"] == far_exp) & (fo_df["opt"] == "CE") &
                  (fo_df["price"] > 0.5) & (fo_df["oi"] >= MIN_OI)],
            spot
        ).dropna(subset=["iv", "delta"])

        cal_merge = pd.merge(ce_near, opts_far, on="stk", suffixes=("_n", "_f"))
        cal_merge = cal_merge[(cal_merge["stk"] >= spot * 0.98) & (cal_merge["stk"] <= spot * 1.06)]
        best_cal = None
        for _, r in cal_merge.iterrows():
            debit = r["price_f"] - r["price_n"]
            if debit <= 0 or (debit / r["price_f"]) > 0.55:
                continue
            net_theta = r["theta_f"] - r["theta_n"]
            net_vega = r["vega_f"] - r["vega_n"]
            net_delta = r["delta_f"] - r["delta_n"]
            iv_skew = (r["iv_n"] - r["iv_f"]) * 100.0
            vt_days = (net_vega / net_theta) if net_theta > 0 else 999.0
            if vt_days > 10.0:
                continue
            # Estimate target profit ~35% of debit; approximate PoP around strike +/- 0.6 SD
            est_reward = debit * 0.45
            score = (iv_skew * 4.0) + ((10.0 - vt_days) * 3.5) + 45.0
            if best_cal is None or score > best_cal["Score"]:
                best_cal = {
                    "Strategy": "3. Bullish Call Calendar",
                    "Expiry": f"{near_exp} / {far_exp}",
                    "DTE": f"{near_dte}/{far_dte}",
                    "Legs": f"BUY {far_exp.strftime('%d%b')} {int(r['stk'])} CE @{r['price_f']:.1f} | SELL {near_exp.strftime('%d%b')} {int(r['stk'])} CE @{r['price_n']:.1f}",
                    "Net_Cost_Credit": f"Debit {debit:.2f} (Rs {debit*lot:,.0f})",
                    "Max_Risk_Rs": round(debit * lot, 0),
                    "Max_Reward_Rs": round(est_reward * lot, 0),
                    "RR_Ratio": "1:0.45 (Est)",
                    "Breakeven": round(r["stk"], 2),
                    "PoP_%": 52.0,
                    "Net_Delta": round(net_delta, 3),
                    "Net_Theta": round(net_theta, 2),
                    "Suitability_Note": f"Slow drift to {int(r['stk'])}; IV Skew {iv_skew:+.1f}%, V/T {vt_days:.1f}d",
                    "Score": round(score, 2)
                }
        if best_cal:
            deals.append(best_cal)

    # --------------------------------------------------------------------------
    # 4. NAKED LONG CALL (Buy ATM / Slightly ITM CE)
    # --------------------------------------------------------------------------
    best_nc = None
    nc_cands = ce_near[(ce_near["delta"] >= 0.45) & (ce_near["delta"] <= 0.65)]
    for _, L in nc_cands.iterrows():
        debit = L["price"]
        be = L["stk"] + debit
        pop = pop_above(spot, be, T_near, RISK_FREE_RATE, L["iv"])
        # 1 SD target reward
        one_sd_target = spot * (1.0 + L["iv"] * np.sqrt(T_near))
        est_reward = max(0.0, one_sd_target - be)
        rr = est_reward / debit if debit > 0 else 0.0
        strong_bonus = 8.0 if trend_label == "Strong Uptrend" and rsi < 68 else 0.0
        score = (pop * 0.85) + (L["delta"] * 30.0) + (rr * 10.0) + strong_bonus
        if best_nc is None or score > best_nc["Score"]:
            best_nc = {
                "Strategy": "4. Naked Long Call",
                "Expiry": str(near_exp),
                "DTE": near_dte,
                "Legs": f"BUY {int(L['stk'])} CE @{debit:.1f}",
                "Net_Cost_Credit": f"Debit {debit:.2f} (Rs {debit*lot:,.0f})",
                "Max_Risk_Rs": round(debit * lot, 0),
                "Max_Reward_Rs": round(est_reward * lot, 0),
                "RR_Ratio": f"1:{rr:.2f} (1SD)",
                "Breakeven": round(be, 2),
                "PoP_%": pop,
                "Net_Delta": round(L["delta"], 3),
                "Net_Theta": round(L["theta"], 2),
                "Suitability_Note": f"Unlimited upside; IV {L['iv']*100:.1f}%, needs fast move",
                "Score": round(score, 2)
            }
    if best_nc:
        deals.append(best_nc)

    # --------------------------------------------------------------------------
    # 5. LONG FUTURE + PROTECTIVE PUT (Married Put - like your MARUTI setup)
    # --------------------------------------------------------------------------
    hedge_pes = pe_near[(pe_near["stk"] >= spot * 0.94) & (pe_near["stk"] <= spot * 0.985)]
    if not hedge_pes.empty:
        # Pick ~3% OTM Put hedge
        H = hedge_pes.iloc[(hedge_pes["stk"] - spot * 0.97).abs().argsort()[:1]].iloc[0]
        fut_px = near_fut["price"]
        put_px = H["price"]
        max_risk_pts = max(0.0, (fut_px - H["stk"]) + put_px)
        be = fut_px + put_px
        pop = pop_above(spot, be, T_near, RISK_FREE_RATE, H["iv"])
        one_sd_target = spot * (1.0 + H["iv"] * np.sqrt(T_near))
        est_reward = max(0.0, one_sd_target - be)
        rr = est_reward / max_risk_pts if max_risk_pts > 0 else 0.0
        net_delta = 1.0 + H["delta"]
        net_theta = H["theta"]
        score = (pop * 0.80) + (net_delta * 25.0) + (rr * 12.0)
        deals.append({
            "Strategy": "5. Long Future + Put Hedge",
            "Expiry": str(near_exp),
            "DTE": near_dte,
            "Legs": f"BUY FUT @{fut_px:.1f} | BUY {int(H['stk'])} PE @{put_px:.1f}",
            "Net_Cost_Credit": f"Fut {fut_px:.1f} + Put {put_px:.1f}",
            "Max_Risk_Rs": round(max_risk_pts * lot, 0),
            "Max_Reward_Rs": round(est_reward * lot, 0),
            "RR_Ratio": f"1:{rr:.2f} (1SD)",
            "Breakeven": round(be, 2),
            "PoP_%": pop,
            "Net_Delta": round(net_delta, 3),
            "Net_Theta": round(net_theta, 2),
            "Suitability_Note": f"1:1 breakout participation with hard floor at {int(H['stk'])}",
            "Score": round(score, 2)
        })

    return deals


def evaluate_bearish_strategies(fo_df: pd.DataFrame, spot: float, trend_row: pd.Series, lot: int) -> list:
    deals = []
    rsi = float(trend_row["RSI14"]) if pd.notna(trend_row["RSI14"]) else 50.0
    trend_label = trend_row["Daily_Trend"]

    fut_df = fo_df[(fo_df["opt"] == "XX") & (fo_df["dte"] >= 7)].sort_values("expdt_dt")
    if fut_df.empty:
        return deals

    near_exp = fut_df["expdt_dt"].iloc[0]
    far_exp = fut_df["expdt_dt"].iloc[1] if len(fut_df) > 1 else None
    near_fut = fut_df.iloc[0]
    near_dte = int(near_fut["dte"])
    T_near = near_dte / 365.0

    opts_near = enrich_options(
        fo_df[(fo_df["expdt_dt"] == near_exp) & (fo_df["opt"].isin(["CE", "PE"])) &
              (fo_df["price"] > 0.5) & (fo_df["oi"] >= MIN_OI)],
        spot
    )
    ce_near = opts_near[(opts_near["opt"] == "CE") & (opts_near["tvol"] >= MIN_TVOL)].dropna(subset=["iv", "delta"])
    pe_near = opts_near[(opts_near["opt"] == "PE") & (opts_near["tvol"] >= MIN_TVOL)].dropna(subset=["iv", "delta"])

    otm_pe = pe_near[pe_near["stk"] <= spot]
    put_wall = otm_pe.loc[otm_pe["oi"].idxmax(), "stk"] if not otm_pe.empty else spot * 0.95
    otm_ce = ce_near[ce_near["stk"] >= spot]
    call_wall = otm_ce.loc[otm_ce["oi"].idxmax(), "stk"] if not otm_ce.empty else spot * 1.05

    # --------------------------------------------------------------------------
    # 1. BEAR PUT SPREAD (Buy ATM/Slightly ITM PE + Sell OTM PE)
    # --------------------------------------------------------------------------
    best_bps = None
    longs = pe_near[(pe_near["delta"] <= -0.48) & (pe_near["delta"] >= -0.68)]
    shorts = pe_near[(pe_near["delta"] <= -0.18) & (pe_near["delta"] >= -0.38)]
    for _, L in longs.iterrows():
        for _, S_leg in shorts.iterrows():
            if S_leg["stk"] >= L["stk"]:
                continue
            width = L["stk"] - S_leg["stk"]
            debit = L["price"] - S_leg["price"]
            if debit <= 0 or debit >= width * 0.55:
                continue
            max_prof = width - debit
            rr = max_prof / debit
            be = L["stk"] - debit
            pop = pop_below(spot, be, T_near, RISK_FREE_RATE, L["iv"])
            net_delta = L["delta"] - S_leg["delta"]  # Negative delta
            net_theta = L["theta"] - S_leg["theta"]
            wall_bonus = 5.0 if S_leg["stk"] >= put_wall else 0.0
            score = (rr * 22.0) + (pop * 0.65) + (abs(net_delta) * 25.0) + wall_bonus
            if best_bps is None or score > best_bps["Score"]:
                best_bps = {
                    "Strategy": "1. Bear Put Spread",
                    "Expiry": str(near_exp),
                    "DTE": near_dte,
                    "Legs": f"BUY {int(L['stk'])} PE @{L['price']:.1f} | SELL {int(S_leg['stk'])} PE @{S_leg['price']:.1f}",
                    "Net_Cost_Credit": f"Debit {debit:.2f} (Rs {debit*lot:,.0f})",
                    "Max_Risk_Rs": round(debit * lot, 0),
                    "Max_Reward_Rs": round(max_prof * lot, 0),
                    "RR_Ratio": f"1:{rr:.2f}",
                    "Breakeven": round(be, 2),
                    "PoP_%": pop,
                    "Net_Delta": round(net_delta, 3),
                    "Net_Theta": round(net_theta, 2),
                    "Suitability_Note": f"Best defined-risk breakdown play; Put OI wall at {int(put_wall)}",
                    "Score": round(score, 2)
                }
    if best_bps:
        deals.append(best_bps)

    # --------------------------------------------------------------------------
    # 2. BEAR CALL SPREAD (Credit Spread: Sell ATM/OTM CE + Buy Higher OTM CE)
    # --------------------------------------------------------------------------
    best_bcs = None
    short_ces = ce_near[(ce_near["delta"] >= 0.25) & (ce_near["delta"] <= 0.45)]
    long_ces = ce_near[(ce_near["delta"] >= 0.08) & (ce_near["delta"] <= 0.24)]
    for _, S_leg in short_ces.iterrows():
        for _, L in long_ces.iterrows():
            if L["stk"] <= S_leg["stk"]:
                continue
            width = L["stk"] - S_leg["stk"]
            credit = S_leg["price"] - L["price"]
            if credit <= 0 or credit < width * 0.22:
                continue
            max_risk = width - credit
            rr = credit / max_risk
            be = S_leg["stk"] + credit
            pop = pop_below(spot, be, T_near, RISK_FREE_RATE, S_leg["iv"])
            net_delta = L["delta"] - S_leg["delta"]  # Negative delta
            net_theta = (-S_leg["theta"]) + L["theta"]
            rsi_bonus = 6.0 if rsi < 38 else 0.0
            score = (rr * 30.0) + (pop * 0.70) + (net_theta * 2.0) + rsi_bonus
            if best_bcs is None or score > best_bcs["Score"]:
                best_bcs = {
                    "Strategy": "2. Bear Call Spread (Credit)",
                    "Expiry": str(near_exp),
                    "DTE": near_dte,
                    "Legs": f"SELL {int(S_leg['stk'])} CE @{S_leg['price']:.1f} | BUY {int(L['stk'])} CE @{L['price']:.1f}",
                    "Net_Cost_Credit": f"Credit {credit:.2f} (Rs {credit*lot:,.0f})",
                    "Max_Risk_Rs": round(max_risk * lot, 0),
                    "Max_Reward_Rs": round(credit * lot, 0),
                    "RR_Ratio": f"1:{rr:.2f}",
                    "Breakeven": round(be, 2),
                    "PoP_%": pop,
                    "Net_Delta": round(net_delta, 3),
                    "Net_Theta": round(net_theta, 2),
                    "Suitability_Note": f"High PoP credit spread; Call OI resistance at {int(call_wall)}",
                    "Score": round(score, 2)
                }
    if best_bcs:
        deals.append(best_bcs)

    # --------------------------------------------------------------------------
    # 3. LONG PUT CALENDAR (Buy Far PE + Sell Near PE at ATM / Downside Strike)
    # --------------------------------------------------------------------------
    if far_exp is not None:
        far_fut = fut_df.iloc[1]
        far_dte = int(far_fut["dte"])
        opts_far = enrich_options(
            fo_df[(fo_df["expdt_dt"] == far_exp) & (fo_df["opt"] == "PE") &
                  (fo_df["price"] > 0.5) & (fo_df["oi"] >= MIN_OI)],
            spot
        ).dropna(subset=["iv", "delta"])

        cal_merge = pd.merge(pe_near, opts_far, on="stk", suffixes=("_n", "_f"))
        cal_merge = cal_merge[(cal_merge["stk"] >= spot * 0.94) & (cal_merge["stk"] <= spot * 1.02)]
        best_cal = None
        for _, r in cal_merge.iterrows():
            debit = r["price_f"] - r["price_n"]
            if debit <= 0 or (debit / r["price_f"]) > 0.55:
                continue
            net_theta = r["theta_f"] - r["theta_n"]
            net_vega = r["vega_f"] - r["vega_n"]
            net_delta = r["delta_f"] - r["delta_n"]
            iv_skew = (r["iv_n"] - r["iv_f"]) * 100.0
            vt_days = (net_vega / net_theta) if net_theta > 0 else 999.0
            if vt_days > 10.0:
                continue
            est_reward = debit * 0.45
            score = (iv_skew * 4.0) + ((10.0 - vt_days) * 3.5) + 45.0
            if best_cal is None or score > best_cal["Score"]:
                best_cal = {
                    "Strategy": "3. Bearish Put Calendar",
                    "Expiry": f"{near_exp} / {far_exp}",
                    "DTE": f"{near_dte}/{far_dte}",
                    "Legs": f"BUY {far_exp.strftime('%d%b')} {int(r['stk'])} PE @{r['price_f']:.1f} | SELL {near_exp.strftime('%d%b')} {int(r['stk'])} PE @{r['price_n']:.1f}",
                    "Net_Cost_Credit": f"Debit {debit:.2f} (Rs {debit*lot:,.0f})",
                    "Max_Risk_Rs": round(debit * lot, 0),
                    "Max_Reward_Rs": round(est_reward * lot, 0),
                    "RR_Ratio": "1:0.45 (Est)",
                    "Breakeven": round(r["stk"], 2),
                    "PoP_%": 52.0,
                    "Net_Delta": round(net_delta, 3),
                    "Net_Theta": round(net_theta, 2),
                    "Suitability_Note": f"Slow drift to {int(r['stk'])}; IV Skew {iv_skew:+.1f}%, V/T {vt_days:.1f}d",
                    "Score": round(score, 2)
                }
        if best_cal:
            deals.append(best_cal)

    # --------------------------------------------------------------------------
    # 4. NAKED LONG PUT (Buy ATM / Slightly ITM PE)
    # --------------------------------------------------------------------------
    best_np = None
    np_cands = pe_near[(pe_near["delta"] <= -0.45) & (pe_near["delta"] >= -0.65)]
    for _, L in np_cands.iterrows():
        debit = L["price"]
        be = L["stk"] - debit
        pop = pop_below(spot, be, T_near, RISK_FREE_RATE, L["iv"])
        one_sd_target = spot * (1.0 - L["iv"] * np.sqrt(T_near))
        est_reward = max(0.0, be - one_sd_target)
        rr = est_reward / debit if debit > 0 else 0.0
        strong_bonus = 8.0 if trend_label == "Strong Downtrend" and rsi > 32 else 0.0
        score = (pop * 0.85) + (abs(L["delta"]) * 30.0) + (rr * 10.0) + strong_bonus
        if best_np is None or score > best_np["Score"]:
            best_np = {
                "Strategy": "4. Naked Long Put",
                "Expiry": str(near_exp),
                "DTE": near_dte,
                "Legs": f"BUY {int(L['stk'])} PE @{debit:.1f}",
                "Net_Cost_Credit": f"Debit {debit:.2f} (Rs {debit*lot:,.0f})",
                "Max_Risk_Rs": round(debit * lot, 0),
                "Max_Reward_Rs": round(est_reward * lot, 0),
                "RR_Ratio": f"1:{rr:.2f} (1SD)",
                "Breakeven": round(be, 2),
                "PoP_%": pop,
                "Net_Delta": round(L["delta"], 3),
                "Net_Theta": round(L["theta"], 2),
                "Suitability_Note": f"High-momentum crash play; IV {L['iv']*100:.1f}%",
                "Score": round(score, 2)
            }
    if best_np:
        deals.append(best_np)

    # --------------------------------------------------------------------------
    # 5. SHORT FUTURE + PROTECTIVE CALL (Married Call)
    # --------------------------------------------------------------------------
    hedge_ces = ce_near[(ce_near["stk"] >= spot * 1.015) & (ce_near["stk"] <= spot * 1.06)]
    if not hedge_ces.empty:
        H = hedge_ces.iloc[(hedge_ces["stk"] - spot * 1.03).abs().argsort()[:1]].iloc[0]
        fut_px = near_fut["price"]
        call_px = H["price"]
        max_risk_pts = max(0.0, (H["stk"] - fut_px) + call_px)
        be = fut_px - call_px
        pop = pop_below(spot, be, T_near, RISK_FREE_RATE, H["iv"])
        one_sd_target = spot * (1.0 - H["iv"] * np.sqrt(T_near))
        est_reward = max(0.0, be - one_sd_target)
        rr = est_reward / max_risk_pts if max_risk_pts > 0 else 0.0
        net_delta = -1.0 + H["delta"]
        net_theta = H["theta"]
        score = (pop * 0.80) + (abs(net_delta) * 25.0) + (rr * 12.0)
        deals.append({
            "Strategy": "5. Short Future + Call Hedge",
            "Expiry": str(near_exp),
            "DTE": near_dte,
            "Legs": f"SELL FUT @{fut_px:.1f} | BUY {int(H['stk'])} CE @{call_px:.1f}",
            "Net_Cost_Credit": f"Short Fut {fut_px:.1f} + Call {call_px:.1f}",
            "Max_Risk_Rs": round(max_risk_pts * lot, 0),
            "Max_Reward_Rs": round(est_reward * lot, 0),
            "RR_Ratio": f"1:{rr:.2f} (1SD)",
            "Breakeven": round(be, 2),
            "PoP_%": pop,
            "Net_Delta": round(net_delta, 3),
            "Net_Theta": round(net_theta, 2),
            "Suitability_Note": f"1:1 downside participation with hard ceiling at {int(H['stk'])}",
            "Score": round(score, 2)
        })

    return deals


# ==============================================================================
# 5. MAIN CLI ENTRYPOINT
# ==============================================================================
def main():
    parser = argparse.ArgumentParser(description="Find best F&O strategy deal for a symbol from saved trend CSV.")
    parser.add_argument("symbol", type=str, help="NSE F&O Symbol (e.g., MARUTI, RELIANCE, HCLTECH)")
    parser.add_argument("--trend-csv", type=str, default=DEFAULT_TREND_CSV,
                        help="Path to fno_trends_YYYY-MM-DD.csv")
    parser.add_argument("--date", type=str, default=None,
                        help="Override F&O trade date YYYY-MM-DD (default: Date from trend CSV)")
    parser.add_argument("--bias", type=str, choices=["AUTO", "LONG", "SHORT", "ALL"], default="AUTO",
                        help="Force LONG, SHORT, ALL, or AUTO from CSV Daily_Trend")
    args = parser.parse_args()

    sym = args.symbol.strip().upper()
    if not os.path.exists(args.trend_csv):
        raise FileNotFoundError(f"Trend CSV not found: {args.trend_csv}")

    tdf = pd.read_csv(args.trend_csv)
    tdf["Symbol"] = tdf["Symbol"].str.strip().str.upper()
    match = tdf[tdf["Symbol"] == sym]
    if match.empty:
        raise ValueError(f"Symbol '{sym}' not found in {args.trend_csv}")

    trend_row = match.iloc[0]
    as_of_date = args.date if args.date else str(trend_row["Date"])
    daily_trend = str(trend_row["Daily_Trend"])

    # Determine directional bias
    if args.bias == "AUTO":
        if "Uptrend" in daily_trend or "Recovery" in daily_trend:
            bias = "LONG"
        elif "Downtrend" in daily_trend or "Weakening" in daily_trend:
            bias = "SHORT"
        else:
            bias = "ALL"
    else:
        bias = args.bias

    cn_fo = get_stockdata_conn()
    try:
        fo_df = load_fo_chain(cn_fo, sym, as_of_date)
    finally:
        cn_fo.close()

    spot = fo_df["cash"].max() if fo_df["cash"].max() > 0 else float(trend_row["Close"])
    lot = int(fo_df["lot"].max())

    print("\n" + "=" * 88)
    print(f"F&O STRATEGY RECOMMENDER | SYMBOL: {sym} | DATE: {as_of_date} | SPOT: {spot:.2f} | LOT: {lot}")
    print("=" * 88)
    print(f"Saved Trend Analysis -> Daily: {daily_trend} | Weekly: {trend_row['Weekly_Trend']} | "
          f"RSI14: {trend_row['RSI14']} | 1D: {trend_row['1D_%']}% | 20D: {trend_row['20D_%']}% | "
          f"F&O Buildup: {trend_row['FO_Buildup']}")
    print(f"Selected Directional Mode: {bias}")
    print("-" * 88)

    deals = []
    if bias in ("LONG", "ALL"):
        deals.extend(evaluate_bullish_strategies(fo_df, spot, trend_row, lot))
    if bias in ("SHORT", "ALL"):
        deals.extend(evaluate_bearish_strategies(fo_df, spot, trend_row, lot))

    if not deals:
        print("No liquid F&O deals passed minimum volume/OI filters for this symbol.")
        return

    res_df = pd.DataFrame(deals).sort_values("Score", ascending=False).reset_index(drop=True)
    best_pick = res_df.iloc[0]

    print(f"\n>>> TOP RECOMMENDED DEAL: {best_pick['Strategy']} (Score: {best_pick['Score']}) <<<")
    print(f"    Action   : {best_pick['Legs']}  [Exp: {best_pick['Expiry']} | DTE: {best_pick['DTE']}]")
    print(f"    Cost/Cr  : {best_pick['Net_Cost_Credit']} | Max Risk: Rs {best_pick['Max_Risk_Rs']:,.0f} | "
          f"Max Reward: Rs {best_pick['Max_Reward_Rs']:,.0f} | R:R = {best_pick['RR_Ratio']}")
    print(f"    Metrics  : Breakeven = {best_pick['Breakeven']} | PoP = {best_pick['PoP_%']}% | "
          f"Delta = {best_pick['Net_Delta']} | Theta = {best_pick['Net_Theta']}/day")
    print(f"    Rationale: {best_pick['Suitability_Note']}\n")

    cols = ["Strategy", "Legs", "Net_Cost_Credit", "Max_Risk_Rs", "Max_Reward_Rs", "RR_Ratio", "Breakeven", "PoP_%", "Score"]
    print("--- ALL EVALUATED STRATEGIES (RANKED) ---")
    print(res_df[cols].to_string(index=False))

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    out_file = os.path.join(OUTPUT_DIR, f"fotrade_{sym}_{as_of_date}.csv")
    res_df.to_csv(out_file, index=False)
    print(f"\nSaved detailed deal breakdown to: {out_file}")


if __name__ == "__main__":
    main()