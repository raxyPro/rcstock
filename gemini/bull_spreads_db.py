"""bull_spreads_db.py - Scan entire stockdata.tblfo database for Top 10 Bull Call Spreads
and Top 10 Bull Put Spreads on any historical or latest date (via CLI --date or interactive prompt).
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
# 1. PATHS & CONFIGURABLE CONSTANTS
# ==============================================================================
BASE_DIR = r"C:\Users\Hp\Dropbox\AppDev\rcstock"
TRADE_ENV = os.path.join(BASE_DIR, "trade", ".env")
WEB_ENV = os.path.join(BASE_DIR, "web", ".env")
OUTPUT_DIR = os.path.join(BASE_DIR, "gemini", "output", "bull_spreads")

RISK_FREE_RATE = 0.0675


# ==============================================================================
# 2. DATABASE CONNECTION & DATA LOADER (READ-ONLY)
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


def get_db_date_bounds(cn_fo) -> tuple[str, str]:
    cur = cn_fo.cursor()
    cur.execute("SELECT MIN(dt), MAX(dt) FROM tblfo")
    row = cur.fetchone()
    cur.close()
    if not row or not row[0] or not row[1]:
        raise RuntimeError("stockdata.tblfo has no date records.")
    return str(row[0]), str(row[1])


def check_date_exists(cn_fo, target_date: str) -> bool:
    cur = cn_fo.cursor()
    cur.execute("SELECT 1 FROM tblfo WHERE dt = %s LIMIT 1", (target_date,))
    exists = cur.fetchone() is not None
    cur.close()
    return exists


def load_all_fo_for_date(cn_fo, as_of_date: str) -> pd.DataFrame:
    """Fetches all Futures (XX) and Options (CE/PE) across all symbols for a single date."""
    sql = """
        SELECT dt, sym, opt, expdt, stk, cls, stlcls, oi, chg_oi, tvol, cash, lot
        FROM tblfo
        WHERE dt = %s AND expdt >= %s
    """
    df = pd.read_sql(sql, cn_fo, params=[as_of_date, as_of_date])
    if df.empty:
        return df

    for col in ["stk", "cls", "stlcls", "oi", "chg_oi", "tvol", "cash", "lot"]:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)

    d_obj = dt.date.fromisoformat(as_of_date)
    df["expdt_dt"] = pd.to_datetime(df["expdt"]).dt.date
    df["dte"] = (df["expdt_dt"] - d_obj).apply(lambda d: d.days)
    # Official NSE close (cls); fallback to settlement price if zero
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


# ==============================================================================
# 4. UNIVERSE SCANNER: BULL CALL SPREADS & BULL PUT SPREADS
# ==============================================================================
def scan_universe_bull_spreads(
    fo_df: pd.DataFrame,
    min_dte: int = 7,
    max_dte: int = 45,
    min_tvol: int = 20,
    min_oi: int = 100,
    bcs_max_debit_width: float = 0.45,
    bcs_max_be_pct: float = 2.5,
    bcs_min_pop: float = 40.0,
    bps_min_credit_width: float = 0.25,
    bps_min_pop: float = 60.0,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    bcs_all = []
    bps_all = []

    for sym, grp in fo_df.groupby("sym"):
        # Identify monthly expiries (those having opt == 'XX') within target DTE window
        futs = grp[(grp["opt"] == "XX") & (grp["dte"] >= min_dte) & (grp["dte"] <= max_dte)].sort_values("expdt_dt")
        if futs.empty:
            continue

        target_exp = futs["expdt_dt"].iloc[0]
        dte = int(futs["dte"].iloc[0])
        T = dte / 365.0
        lot = int(futs["lot"].iloc[0])
        spot = grp["cash"].max() if grp["cash"].max() > 0 else float(futs["price"].iloc[0])
        if spot <= 0:
            continue

        opts = grp[
            (grp["expdt_dt"] == target_exp) &
            (grp["opt"].isin(["CE", "PE"])) &
            (grp["price"] > 1.0) &
            (grp["tvol"] >= min_tvol) &
            (grp["oi"] >= min_oi) &
            (grp["stk"] >= spot * 0.90) &
            (grp["stk"] <= spot * 1.10)
        ].copy().reset_index(drop=True)

        if opts.empty:
            continue

        # Compute IV & Greeks
        greeks = [
            compute_greeks(spot, r["stk"], T, RISK_FREE_RATE,
                           solve_iv(r["price"], spot, r["stk"], T, RISK_FREE_RATE, r["opt"]), r["opt"])
            for _, r in opts.iterrows()
        ]
        opts = pd.concat([opts, pd.DataFrame(greeks)], axis=1).dropna(subset=["iv", "delta"])

        ce_df = opts[opts["opt"] == "CE"]
        pe_df = opts[opts["opt"] == "PE"]

        # Call OI Resistance Wall & Put OI Support Wall
        otm_ce = ce_df[ce_df["stk"] >= spot]
        call_wall = int(otm_ce.loc[otm_ce["oi"].idxmax(), "stk"]) if not otm_ce.empty else 0
        otm_pe = pe_df[pe_df["stk"] <= spot]
        put_wall = int(otm_pe.loc[otm_pe["oi"].idxmax(), "stk"]) if not otm_pe.empty else 0

        # ----------------------------------------------------------------------
        # A. BULL CALL SPREAD (Debit: Buy ATM/ITM CE + Sell OTM CE)
        # ----------------------------------------------------------------------
        best_bcs = None
        long_ces = ce_df[(ce_df["delta"] >= 0.48) & (ce_df["delta"] <= 0.68)]
        short_ces = ce_df[(ce_df["delta"] >= 0.18) & (ce_df["delta"] <= 0.38)]

        for _, L in long_ces.iterrows():
            for _, S_leg in short_ces.iterrows():
                if S_leg["stk"] <= L["stk"]:
                    continue
                width = S_leg["stk"] - L["stk"]
                debit = L["price"] - S_leg["price"]
                if debit <= 0 or (debit / width) > bcs_max_debit_width:
                    continue

                max_prof = width - debit
                rr = max_prof / debit
                be = L["stk"] + debit
                be_dist_pct = ((be - spot) / spot) * 100.0
                pop = pop_above(spot, be, T, RISK_FREE_RATE, L["iv"])
                if be_dist_pct > bcs_max_be_pct or pop < bcs_min_pop:
                    continue

                net_delta = L["delta"] - S_leg["delta"]
                net_theta = L["theta"] - S_leg["theta"]
                iv_edge = (S_leg["iv"] - L["iv"]) * 100.0
                wall_bonus = 4.0 if (call_wall > 0 and S_leg["stk"] <= call_wall) else 0.0
                score = (rr * 24.0) + (pop * 0.65) + (net_delta * 28.0) + (iv_edge * 2.0) + wall_bonus

                if best_bcs is None or score > best_bcs["Score"]:
                    best_bcs = {
                        "Symbol": sym,
                        "Spot": round(spot, 2),
                        "Expiry": str(target_exp),
                        "DTE": dte,
                        "Lot": lot,
                        "Buy_CE": int(L["stk"]),
                        "Sell_CE": int(S_leg["stk"]),
                        "Call_Wall": call_wall,
                        "Buy_Px": round(L["price"], 2),
                        "Sell_Px": round(S_leg["price"], 2),
                        "Net_Debit": round(debit, 2),
                        "Max_Risk_Rs": round(debit * lot, 0),
                        "Max_Reward_Rs": round(max_prof * lot, 0),
                        "RR_Ratio": f"1:{rr:.2f}",
                        "Breakeven": round(be, 2),
                        "BE_Dist_%": round(be_dist_pct, 2),
                        "PoP_%": pop,
                        "Net_Delta": round(net_delta, 3),
                        "Net_Theta": round(net_theta, 2),
                        "Score": round(score, 2),
                    }
        if best_bcs:
            bcs_all.append(best_bcs)

        # ----------------------------------------------------------------------
        # B. BULL PUT SPREAD (Credit: Sell ATM/OTM PE + Buy Lower OTM PE)
        # ----------------------------------------------------------------------
        best_bps = None
        short_pes = pe_df[(pe_df["delta"] >= -0.42) & (pe_df["delta"] <= -0.22)]
        long_pes = pe_df[(pe_df["delta"] >= -0.21) & (pe_df["delta"] <= -0.07)]

        for _, S_leg in short_pes.iterrows():
            for _, L in long_pes.iterrows():
                if L["stk"] >= S_leg["stk"]:
                    continue
                width = S_leg["stk"] - L["stk"]
                credit = S_leg["price"] - L["price"]
                if credit <= 0 or (credit / width) < bps_min_credit_width:
                    continue

                max_risk = width - credit
                rr = credit / max_risk
                be = S_leg["stk"] - credit
                cushion_pct = ((spot - be) / spot) * 100.0
                pop = pop_above(spot, be, T, RISK_FREE_RATE, S_leg["iv"])
                if pop < bps_min_pop:
                    continue

                net_delta = (-S_leg["delta"]) - (-L["delta"])  # Positive delta
                net_theta = (-S_leg["theta"]) + L["theta"]     # Positive daily theta
                iv_edge = (S_leg["iv"] - L["iv"]) * 100.0      # Positive = selling richer skew
                wall_bonus = 4.0 if (put_wall > 0 and S_leg["stk"] >= put_wall) else 0.0
                score = (rr * 35.0) + (pop * 0.70) + (cushion_pct * 3.0) + (iv_edge * 2.0) + wall_bonus

                if best_bps is None or score > best_bps["Score"]:
                    best_bps = {
                        "Symbol": sym,
                        "Spot": round(spot, 2),
                        "Expiry": str(target_exp),
                        "DTE": dte,
                        "Lot": lot,
                        "Sell_PE": int(S_leg["stk"]),
                        "Buy_PE": int(L["stk"]),
                        "Put_Wall": put_wall,
                        "Sell_Px": round(S_leg["price"], 2),
                        "Buy_Px": round(L["price"], 2),
                        "Net_Credit": round(credit, 2),
                        "Max_Reward_Rs": round(credit * lot, 0),
                        "Max_Risk_Rs": round(max_risk * lot, 0),
                        "RR_Ratio": f"1:{rr:.2f}",
                        "Breakeven": round(be, 2),
                        "Cushion_%": round(cushion_pct, 2),
                        "PoP_%": pop,
                        "Net_Delta": round(net_delta, 3),
                        "Net_Theta": round(net_theta, 2),
                        "Score": round(score, 2),
                    }
        if best_bps:
            bps_all.append(best_bps)

    bcs_df = pd.DataFrame(bcs_all).sort_values("Score", ascending=False).reset_index(drop=True) if bcs_all else pd.DataFrame()
    bps_df = pd.DataFrame(bps_all).sort_values("Score", ascending=False).reset_index(drop=True) if bps_all else pd.DataFrame()
    return bcs_df, bps_df


# ==============================================================================
# 5. CLI & INTERACTIVE DATE PROMPT
# ==============================================================================
def resolve_trade_date(cn_fo, cli_date: str | None) -> str:
    min_dt, max_dt = get_db_date_bounds(cn_fo)
    if cli_date:
        target = cli_date.strip()
    else:
        print(f"\nDatabase stockdata.tblfo available date range: {min_dt} to {max_dt}")
        user_in = input(f"Enter trade date (YYYY-MM-DD) [Press Enter for latest {max_dt}]: ").strip()
        target = user_in if user_in else max_dt

    # Validate format
    try:
        dt.date.fromisoformat(target)
    except ValueError:
        raise ValueError(f"Invalid date format '{target}'. Expected YYYY-MM-DD.")

    if not check_date_exists(cn_fo, target):
        raise ValueError(f"No F&O trading data found in stockdata.tblfo for {target} (holiday/weekend or out of range {min_dt}..{max_dt}).")
    return target


def main():
    parser = argparse.ArgumentParser(
        description="Find Top 10 Bull Call Spreads & Top 10 Bull Put Spreads across entire F&O DB."
    )
    parser.add_argument("--date", type=str, default=None,
                        help="Historical or latest trade date (YYYY-MM-DD). If omitted, prompts interactively.")
    parser.add_argument("--min-dte", type=int, default=7, help="Minimum DTE for monthly expiry (default: 7)")
    parser.add_argument("--max-dte", type=int, default=45, help="Maximum DTE for monthly expiry (default: 45)")
    parser.add_argument("--min-tvol", type=int, default=20, help="Minimum traded volume per leg (default: 20)")
    parser.add_argument("--min-oi", type=int, default=100, help="Minimum Open Interest per leg (default: 100)")
    parser.add_argument("--top", type=int, default=10, help="Number of top deals to display (default: 10)")
    args = parser.parse_args()

    cn_fo = get_stockdata_conn()
    try:
        as_of_date = resolve_trade_date(cn_fo, args.date)
        print(f"\nLoading full F&O chain from stockdata.tblfo for {as_of_date}...")
        fo_df = load_all_fo_for_date(cn_fo, as_of_date)
    finally:
        cn_fo.close()

    if fo_df.empty:
        print(f"No active contracts found on {as_of_date}.")
        return

    bcs_df, bps_df = scan_universe_bull_spreads(
        fo_df,
        min_dte=args.min_dte,
        max_dte=args.max_dte,
        min_tvol=args.min_tvol,
        min_oi=args.min_oi,
    )

    print("\n" + "=" * 112)
    print(f"UNIVERSE BULL SPREADS SCANNER | TRADE DATE: {as_of_date} | SYMBOLS SCANNED: {fo_df['sym'].nunique()}")
    print("=" * 112)

    bcs_cols = [
        "Symbol", "Spot", "Expiry", "DTE", "Buy_CE", "Sell_CE", "Call_Wall",
        "Net_Debit", "Max_Risk_Rs", "Max_Reward_Rs", "RR_Ratio", "Breakeven", "BE_Dist_%", "PoP_%", "Score"
    ]
    print(f"\n>>> TOP {args.top} BULL CALL SPREADS (DEBIT DIRECTIONAL BREAKOUTS) <<<")
    if bcs_df.empty:
        print("No Bull Call Spreads passed the liquidity/payoff filters on this date.")
    else:
        print(bcs_df[bcs_cols].head(args.top).to_string(index=False))

    bps_cols = [
        "Symbol", "Spot", "Expiry", "DTE", "Sell_PE", "Buy_PE", "Put_Wall",
        "Net_Credit", "Max_Reward_Rs", "Max_Risk_Rs", "RR_Ratio", "Breakeven", "Cushion_%", "PoP_%", "Score"
    ]
    print(f"\n>>> TOP {args.top} BULL PUT SPREADS (CREDIT HIGH-PROBABILITY SUPPORT PLAYS) <<<")
    if bps_df.empty:
        print("No Bull Put Spreads passed the liquidity/payoff filters on this date.")
    else:
        print(bps_df[bps_cols].head(args.top).to_string(index=False))

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    if not bcs_df.empty:
        bcs_file = os.path.join(OUTPUT_DIR, f"top_bull_call_spreads_{as_of_date}.csv")
        bcs_df.to_csv(bcs_file, index=False)
        print(f"\nSaved all ranked Bull Call Spreads ({len(bcs_df)} symbols) -> {bcs_file}")
    if not bps_df.empty:
        bps_file = os.path.join(OUTPUT_DIR, f"top_bull_put_spreads_{as_of_date}.csv")
        bps_df.to_csv(bps_file, index=False)
        print(f"Saved all ranked Bull Put Spreads  ({len(bps_df)} symbols) -> {bps_file}")


if __name__ == "__main__":
    main()