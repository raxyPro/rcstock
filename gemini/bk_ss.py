"""bk_ss.py - Backtests BUY or SELL Strangles / ATM Straddles (+/- X% away from spot, 0 = ATM)
at the start of each monthly expiry cycle with optional daily EOD Stop-Loss,
using ACTUAL historical option chain prices, strikes, and lot sizes from stockdata.tblfo.
"""
import os
import json
import warnings
import argparse
import datetime as dt
import numpy as np
import pandas as pd
import mysql.connector

warnings.filterwarnings("ignore", message=".*pandas only supports SQLAlchemy connectable.*")

# ==============================================================================
# 1. TOP-LEVEL CONFIGURABLE PARAMETERS (Edit here or override via CLI flags)
# ==============================================================================
DEFAULT_DIR          = "SELL"         # "SELL" (Short Strangle/Straddle) or "BUY" (Long Strangle/Straddle)
DEFAULT_OTM_PCT      = 0.0            # Target OTM strike distance % (0.0 = ATM Straddle, 10.0 = +/-10% Strangle)
DEFAULT_SL_PCT       = 75.0           # Stop-Loss as % of initial combined premium (e.g., 50.0 = 50% of prem; 0 = No SL)
DEFAULT_EXPIRY_LIST  = []             # Specific expiry date(s) e.g. ["2026-11-23"] or [] for date range
DEFAULT_START_DATE   = "2026-01-01"   # Used when DEFAULT_EXPIRY_LIST is empty
DEFAULT_END_DATE     = "2026-11-23"   # Used when DEFAULT_EXPIRY_LIST is empty
DEFAULT_UNIVERSE     = "nifty50"      # "nifty50" or "fo" (entire F&O universe)
DEFAULT_MIN_OI       = 50.0           # Minimum Open Interest on entry strike
DEFAULT_SLIPPAGE_PCT = 0.10           # Brokerage/STT/slippage % of spot

BASE_DIR    = r"C:\Users\Hp\Dropbox\AppDev\rcstock"
TRADE_ENV   = os.path.join(BASE_DIR, "trade", ".env")
WEB_ENV     = os.path.join(BASE_DIR, "web", ".env")
SYMBOLS_CFG = os.path.join(BASE_DIR, "gemini", "symbols_config.json")
OUT_DIR     = os.path.join(BASE_DIR, "gemini", "output")

INDEX_SYMBOLS = {
    "NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY", "NIFTYNXT50", "INDIAVIX"
}

FALLBACK_NIFTY50 = {
    "ADANIENT", "ADANIPORTS", "APOLLOHOSP", "ASIANPAINT", "AXISBANK",
    "BAJAJ-AUTO", "BAJFINANCE", "BAJAJFINSV", "BEL", "BHARTIARTL",
    "BPCL", "BRITANNIA", "CIPLA", "COALINDIA", "DRREDDY",
    "EICHERMOT", "ETERNAL", "GRASIM", "HCLTECH", "HDFCBANK",
    "HDFCLIFE", "HEROMOTOCO", "HINDALCO", "HINDUNILVR", "ICICIBANK",
    "INDUSINDBK", "INFY", "ITC", "JIOFIN", "JSWSTEEL",
    "KOTAKBANK", "LT", "M&M", "MARUTI", "NESTLEIND",
    "NTPC", "ONGC", "POWERGRID", "RELIANCE", "SBILIFE",
    "SBIN", "SHRIRAMFIN", "SUNPHARMA", "TATACONSUM", "TATAMOTORS",
    "TATASTEEL", "TCS", "TECHM", "TITAN", "TRENT", "ULTRACEMCO", "WIPRO"
}


# ==============================================================================
# 2. DATABASE & UNIVERSE HELPERS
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
    cn = mysql.connector.connect(
        host=env.get("FO_DB_HOST", env.get("DB_HOST", "localhost")),
        port=int(env.get("FO_DB_PORT", env.get("DB_PORT", 3306))),
        user=env.get("FO_DB_USER", env.get("DB_USER")),
        password=env.get("FO_DB_PASS", env.get("DB_PASS")),
        database=env.get("FO_DB_NAME", "stockdata"),
        use_pure=True,
        connection_timeout=300,
    )
    # Prevent MySQL from killing long analytical queries
    cur = cn.cursor()
    try:
        cur.execute("SET SESSION max_execution_time = 0")
    except Exception:
        pass
    cur.execute("SET SESSION net_read_timeout = 600")
    cur.execute("SET SESSION net_write_timeout = 600")
    cur.close()
    return cn
    

def get_nifty50_symbols() -> set[str]:
    if os.path.exists(SYMBOLS_CFG):
        try:
            with open(SYMBOLS_CFG, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            raw_list = cfg.get("nse50") or cfg.get("nifty50") or []
            syms = {s.replace(".NS", "").strip().upper() for s in raw_list} - INDEX_SYMBOLS
            if len(syms) >= 45:
                return syms
        except Exception:
            pass
    return FALLBACK_NIFTY50


# ==============================================================================
# 3. EXPIRY CYCLE DISCOVERY DIRECTLY FROM tblfo
# ==============================================================================
def discover_expiry_cycles(cn_fo, start_str: str, end_str: str, target_expiries: list[str] | None = None) -> list[dict]:
    """Finds monthly stock F&O expiry cycles directly from tblfo (by date range or explicit expiry list)."""
    if target_expiries:
        target_dates = sorted({dt.date.fromisoformat(e.strip()) for e in target_expiries if e.strip()})
        q_start = str(target_dates[0] - dt.timedelta(days=45))
        q_end = str(target_dates[-1])
    else:
        target_dates = None
        q_start = str(dt.date.fromisoformat(start_str) - dt.timedelta(days=45))
        q_end = end_str

    dt_df = pd.read_sql(
        "SELECT DISTINCT dt FROM tblfo WHERE dt BETWEEN %s AND %s ORDER BY dt ASC",
        cn_fo,
        params=[q_start, q_end],
    )
    trading_dates = pd.to_datetime(dt_df["dt"]).dt.date.tolist()
    if not trading_dates:
        return []

    exp_df = pd.read_sql(
        """
        SELECT DISTINCT expdt
        FROM tblfo
        WHERE opt = 'XX'
          AND sym NOT IN ('NIFTY', 'BANKNIFTY', 'FINNIFTY', 'MIDCPNIFTY', 'NIFTYNXT50')
          AND expdt BETWEEN %s AND %s
        ORDER BY expdt ASC
        """,
        cn_fo,
        params=[q_start, q_end],
    )
    expiries = pd.to_datetime(exp_df["expdt"]).dt.date.tolist()

    cycles = []
    for i in range(1, len(expiries)):
        prev_exp = expiries[i - 1]
        curr_exp = expiries[i]

        if target_dates is not None:
            if curr_exp not in target_dates:
                continue
        else:
            if curr_exp < dt.date.fromisoformat(start_str) or curr_exp > dt.date.fromisoformat(end_str):
                continue

        valid_entries = [d for d in trading_dates if prev_exp < d < curr_exp]
        valid_exits = [d for d in trading_dates if d <= curr_exp]

        if not valid_entries or not valid_exits:
            continue

        entry_dt = valid_entries[0]
        exit_dt = valid_exits[-1]
        if exit_dt <= entry_dt:
            continue

        cycles.append({
            "cycle": curr_exp.strftime("%Y-%b"),
            "entry_dt": entry_dt,
            "expdt": curr_exp,
            "exit_dt": exit_dt,
        })
    return cycles


# ==============================================================================
# 4. BACKTEST ENGINE USING ACTUAL OPTION PRICES IN tblfo
# ==============================================================================
def run_tblfo_strangle_backtest(
    cn_fo,
    direction: str,
    universe: str,
    otm_pct: float,
    sl_pct: float,
    start_str: str,
    end_str: str,
    target_expiries: list[str] | None,
    min_oi: float,
    slippage_pct: float,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    direction = direction.strip().upper()
    if direction not in ("BUY", "SELL"):
        raise ValueError(f"Invalid direction '{direction}'. Must be 'BUY' or 'SELL'.")

    is_atm = abs(otm_pct) < 1e-9
    use_sl = sl_pct is not None and sl_pct > 0

    cycles = discover_expiry_cycles(cn_fo, start_str, end_str, target_expiries=target_expiries)
    if not cycles:
        return pd.DataFrame(), pd.DataFrame()

    n50_syms = get_nifty50_symbols() if universe == "nifty50" else None
    all_trades = []

    for cyc in cycles:
        entry_dt = cyc["entry_dt"]
        final_exit_dt = cyc["exit_dt"]
        expdt = cyc["expdt"]
        cycle_lbl = cyc["cycle"]

        # Load full cycle EOD data from entry_dt to final_exit_dt for this expiry
        sql_cycle = """
            SELECT dt, sym, opt, stk, cls, stlcls, cash, lot, oi, tvol
            FROM tblfo
            WHERE dt BETWEEN %s AND %s AND expdt = %s
        """
        df_cyc = pd.read_sql(sql_cycle, cn_fo, params=[str(entry_dt), str(final_exit_dt), str(expdt)])
        if df_cyc.empty:
            continue

        df_cyc["dt"] = pd.to_datetime(df_cyc["dt"]).dt.date
        for col in ["stk", "cls", "stlcls", "cash", "lot", "oi", "tvol"]:
            df_cyc[col] = pd.to_numeric(df_cyc[col], errors="coerce").fillna(0.0)
        df_cyc["sym"] = df_cyc["sym"].str.strip().str.upper()
        df_cyc["price"] = np.where(df_cyc["cls"] > 0, df_cyc["cls"], df_cyc["stlcls"])

        df_cyc = df_cyc[~df_cyc["sym"].isin(INDEX_SYMBOLS)]
        if n50_syms is not None:
            df_cyc = df_cyc[df_cyc["sym"].isin(n50_syms)]

        df_ent = df_cyc[df_cyc["dt"] == entry_dt]
        if df_ent.empty:
            continue

        # Pre-index daily futures & options for fast path lookup
        df_after = df_cyc[df_cyc["dt"] > entry_dt]
        if df_after.empty:
            continue

        cycle_dates = sorted(df_after["dt"].unique())
        fut_lookup = (
            df_after[df_after["opt"] == "XX"]
            .assign(spot=lambda d: np.where(d["cash"] > 0, d["cash"], d["price"]))
            .set_index(["sym", "dt"])["spot"]
            .to_dict()
        )
        opt_lookup = (
            df_after[df_after["opt"].isin(["CE", "PE"])]
            .set_index(["sym", "dt", "opt", "stk"])["price"]
            .to_dict()
        )

        for sym, grp in df_ent.groupby("sym", sort=True):
            fut_rows = grp[grp["opt"] == "XX"]
            if fut_rows.empty:
                continue

            lot = int(fut_rows["lot"].max())
            spot_entry = float(fut_rows["cash"].max())
            if spot_entry <= 0:
                spot_entry = float(fut_rows["price"].max())
            if spot_entry <= 0 or lot <= 0:
                continue

            # Ensure symbol has spot data on final expiry/exit date
            if (sym, final_exit_dt) not in fut_lookup or fut_lookup[(sym, final_exit_dt)] <= 0:
                continue

            if is_atm:
                # ATM Straddle: pick closest strike to spot_entry
                target_call = spot_entry
                target_put = spot_entry
                ce_cands = grp[(grp["opt"] == "CE") & (grp["price"] > 0.05) & (grp["oi"] >= min_oi)].copy()
                pe_cands = grp[(grp["opt"] == "PE") & (grp["price"] > 0.05) & (grp["oi"] >= min_oi)].copy()
            else:
                # OTM Strangle: CE >= spot, PE <= spot
                target_call = spot_entry * (1.0 + otm_pct / 100.0)
                target_put = spot_entry * (1.0 - otm_pct / 100.0)
                ce_cands = grp[(grp["opt"] == "CE") & (grp["stk"] >= spot_entry) & (grp["price"] > 0.05) & (grp["oi"] >= min_oi)].copy()
                pe_cands = grp[(grp["opt"] == "PE") & (grp["stk"] <= spot_entry) & (grp["price"] > 0.05) & (grp["oi"] >= min_oi)].copy()

            if ce_cands.empty or pe_cands.empty:
                continue

            ce_cands["dist"] = (ce_cands["stk"] - target_call).abs()
            pe_cands["dist"] = (pe_cands["stk"] - target_put).abs()
            best_ce = ce_cands.sort_values("dist").iloc[0]
            best_pe = pe_cands.sort_values("dist").iloc[0]

            k_call = float(best_ce["stk"])
            k_put = float(best_pe["stk"])
            ce_entry_px = float(best_ce["price"])
            pe_entry_px = float(best_pe["price"])
            entry_prem_pts = ce_entry_px + pe_entry_px

            # Stop-Loss threshold on combined option value
            if use_sl:
                if direction == "SELL":
                    # Short loses when combined option value rises above entry * (1 + sl_pct/100)
                    sl_trigger_pts = entry_prem_pts * (1.0 + sl_pct / 100.0)
                else:
                    # Long loses when combined option value falls below entry * (1 - sl_pct/100)
                    sl_trigger_pts = entry_prem_pts * max(0.0, 1.0 - sl_pct / 100.0)
            else:
                sl_trigger_pts = None

            actual_exit_dt = final_exit_dt
            spot_exit = fut_lookup[(sym, final_exit_dt)]
            ce_exit_px = max(0.0, spot_exit - k_call)
            pe_exit_px = max(0.0, k_put - spot_exit)
            sl_hit = False

            # Walk daily EOD prices to check Stop-Loss (and handle non-expiry final date)
            for d in cycle_dates:
                d_spot = fut_lookup.get((sym, d), 0.0)
                if d_spot <= 0:
                    continue

                ce_intr = max(0.0, d_spot - k_call)
                pe_intr = max(0.0, k_put - d_spot)

                if d < expdt:
                    d_ce_px = opt_lookup.get((sym, d, "CE", k_call), ce_intr)
                    d_pe_px = opt_lookup.get((sym, d, "PE", k_put), pe_intr)
                else:
                    d_ce_px = ce_intr
                    d_pe_px = pe_intr

                curr_comb_pts = d_ce_px + d_pe_px

                if use_sl and d < final_exit_dt:
                    hit = (curr_comb_pts >= sl_trigger_pts) if direction == "SELL" else (curr_comb_pts <= sl_trigger_pts)
                    if hit:
                        sl_hit = True
                        actual_exit_dt = d
                        spot_exit = d_spot
                        ce_exit_px = d_ce_px
                        pe_exit_px = d_pe_px
                        break

                if d == final_exit_dt:
                    actual_exit_dt = d
                    spot_exit = d_spot
                    ce_exit_px = d_ce_px
                    pe_exit_px = d_pe_px
                    break

            exit_val_pts = ce_exit_px + pe_exit_px
            slippage_pts = spot_entry * (slippage_pct / 100.0)

            if direction == "SELL":
                gross_pts = entry_prem_pts - exit_val_pts
            else:
                gross_pts = exit_val_pts - entry_prem_pts

            net_pts = gross_pts - slippage_pts

            prem_pct = (entry_prem_pts / spot_entry) * 100.0
            exit_val_pct = (exit_val_pts / spot_entry) * 100.0
            net_pnl_pct = (net_pts / spot_entry) * 100.0
            net_pnl_rs = net_pts * lot

            if sl_hit:
                outcome = "SL_HIT"
            elif net_pts > 0:
                outcome = "WIN"
            else:
                outcome = "LOSS"

            all_trades.append({
                "Cycle": cycle_lbl,
                "Dir": direction,
                "Entry_Date": str(entry_dt),
                "Exit_Date": str(actual_exit_dt),
                "Expiry_Date": str(final_exit_dt),
                "Symbol": sym,
                "Lot": lot,
                "Entry_Spot": round(spot_entry, 2),
                "Call_Strike": k_call,
                "Call_OTM_Pct": round(((k_call - spot_entry) / spot_entry) * 100.0, 2),
                "Call_Prem": round(ce_entry_px, 2),
                "Put_Strike": k_put,
                "Put_OTM_Pct": round(((spot_entry - k_put) / spot_entry) * 100.0, 2),
                "Put_Prem": round(pe_entry_px, 2),
                "Entry_Prem_Pts": round(entry_prem_pts, 2),
                "Exit_Val_Pts": round(exit_val_pts, 2),
                "Prem_Pct_Spot": round(prem_pct, 2),
                "Exit_Pct_Spot": round(exit_val_pct, 2),
                "Prem_Rs_Lot": round(entry_prem_pts * lot, 0),
                "Exit_Spot": round(spot_exit, 2),
                "Spot_Move_Pct": round(((spot_exit - spot_entry) / spot_entry) * 100.0, 2),
                "Net_PnL_Pct": round(net_pnl_pct, 2),
                "Net_PnL_Rs": round(net_pnl_rs, 0),
                "Outcome": outcome,
            })

    df_trades = pd.DataFrame(all_trades)
    if df_trades.empty:
        return df_trades, pd.DataFrame()

    df_cycles = (
        df_trades.groupby(["Cycle", "Entry_Date", "Expiry_Date"], as_index=False)
        .agg(
            Stocks=("Symbol", "count"),
            Wins=("Outcome", lambda s: (s == "WIN").sum()),
            Losses=("Outcome", lambda s: (s == "LOSS").sum()),
            SL_Hits=("Outcome", lambda s: (s == "SL_HIT").sum()),
            Win_Rate_Pct=("Outcome", lambda s: round((s == "WIN").mean() * 100.0, 1)),
            Avg_Prem_Pct=("Prem_Pct_Spot", lambda x: round(x.mean(), 2)),
            Avg_Exit_Pct=("Exit_Pct_Spot", lambda x: round(x.mean(), 2)),
            Avg_Net_Pct=("Net_PnL_Pct", lambda x: round(x.mean(), 2)),
            Total_Net_Rs=("Net_PnL_Rs", lambda x: round(x.sum(), 0)),
            Worst_Stock_Rs=("Net_PnL_Rs", lambda x: round(x.min(), 0)),
        )
        .sort_values("Expiry_Date")
        .reset_index(drop=True)
    )
    df_cycles["Cum_Net_Pct"] = df_cycles["Avg_Net_Pct"].cumsum().round(2)
    df_cycles["Cum_Net_Rs"] = df_cycles["Total_Net_Rs"].cumsum().round(0)

    return df_trades, df_cycles


# ==============================================================================
# 5. CLI ENTRY POINT
# ==============================================================================
def main():
    parser = argparse.ArgumentParser(description="Backtest BUY/SELL Strangles or ATM Straddles using actual EOD option chain in stockdata.tblfo.")
    parser.add_argument("--dir", type=str, choices=["BUY", "SELL", "buy", "sell"], default=DEFAULT_DIR, help="Trade direction: BUY or SELL")
    parser.add_argument("--pct", type=float, default=DEFAULT_OTM_PCT, help="Target OTM strike distance %% (0 = ATM Straddle)")
    parser.add_argument("--sl-pct", type=float, default=DEFAULT_SL_PCT, help="Stop-Loss %% of initial combined premium (0 = No SL)")
    parser.add_argument("--exp", nargs="+", default=DEFAULT_EXPIRY_LIST, help="Specific expiry date(s) YYYY-MM-DD (e.g. --exp 2026-11-23)")
    parser.add_argument("--universe", choices=["nifty50", "fo"], default=DEFAULT_UNIVERSE, help="Target universe: nifty50 or fo")
    parser.add_argument("--start", type=str, default=DEFAULT_START_DATE, help="Start date YYYY-MM-DD (when --exp not set)")
    parser.add_argument("--end", type=str, default=DEFAULT_END_DATE, help="End date YYYY-MM-DD (when --exp not set)")
    parser.add_argument("--min-oi", type=float, default=DEFAULT_MIN_OI, help="Minimum Open Interest filter on entry strike")
    parser.add_argument("--slippage-pct", type=float, default=DEFAULT_SLIPPAGE_PCT, help="Brokerage/STT/slippage %% of spot")
    args = parser.parse_args()

    direction = args.dir.upper()
    strat_name = "ATM STRADDLE" if abs(args.pct) < 1e-9 else f"+/- {args.pct:g}% OTM STRANGLE"
    sl_lbl = f"SL: {args.sl_pct:g}% OF PREM" if (args.sl_pct and args.sl_pct > 0) else "NO SL"

    cn_fo = get_stockdata_conn()
    try:
        df_trades, df_cycles = run_tblfo_strangle_backtest(
            cn_fo=cn_fo,
            direction=direction,
            universe=args.universe,
            otm_pct=args.pct,
            sl_pct=args.sl_pct,
            start_str=args.start,
            end_str=args.end,
            target_expiries=args.exp if args.exp else None,
            min_oi=args.min_oi,
            slippage_pct=args.slippage_pct,
        )
    finally:
        cn_fo.close()

    if df_trades.empty:
        print("No matching option chain data found in stockdata.tblfo for the given parameters.")
        return

    u_label = "NIFTY 50" if args.universe == "nifty50" else "ALL NSE F&O"
    period_lbl = f"EXPIRY: {', '.join(args.exp)}" if args.exp else f"PERIOD: {args.start} -> {args.end}"

    print("\n" + "=" * 110)
    print(f" ACTUAL TBLFO {direction} {strat_name} BACKTEST | {u_label} | {sl_lbl}")
    print(f" {period_lbl} | EXECUTED TRADES: {len(df_trades)}")
    print("=" * 110)
    print(df_cycles.to_string(index=False))

    win_rate = (df_trades["Outcome"] == "WIN").mean() * 100.0
    sl_rate = (df_trades["Outcome"] == "SL_HIT").mean() * 100.0
    avg_prem_pct = df_trades["Prem_Pct_Spot"].mean()
    avg_exit_pct = df_trades["Exit_Pct_Spot"].mean()
    avg_net_pct = df_trades["Net_PnL_Pct"].mean()
    total_rs = df_trades["Net_PnL_Rs"].sum()
    worst_row = df_trades.loc[df_trades["Net_PnL_Rs"].idxmin()]
    best_row = df_trades.loc[df_trades["Net_PnL_Rs"].idxmax()]

    prem_action = "Collected" if direction == "SELL" else "Paid"
    exit_action = "Paid" if direction == "SELL" else "Received"

    print(f"\n--- OVERALL SUMMARY ({direction} {strat_name} | {u_label} | {sl_lbl}) ---")
    print(f"Net Win Rate                            : {win_rate:.1f}% ({(df_trades['Outcome']=='WIN').sum()}/{len(df_trades)})")
    if args.sl_pct and args.sl_pct > 0:
        print(f"Stop-Loss Hit Rate                      : {sl_rate:.1f}% ({(df_trades['Outcome']=='SL_HIT').sum()}/{len(df_trades)})")
    print(f"Avg Entry Premium {prem_action:<10} / Cycle    : {avg_prem_pct:.2f}% of spot")
    print(f"Avg Exit Value {exit_action:<13} / Cycle    : {avg_exit_pct:.2f}% of spot")
    print(f"Avg Net P&L / Stock / Cycle             : {avg_net_pct:+.2f}% of spot (after {args.slippage_pct}% costs)")
    print(f"Total Cumulative Net P&L (1 Lot Each)   : Rs {total_rs:+,.0f}")
    print(
        f"Best Single Trade                       : {best_row['Symbol']} ({best_row['Cycle']}) -> "
        f"Spot {best_row['Spot_Move_Pct']:+.1f}%, Net Rs {best_row['Net_PnL_Rs']:+,.0f} ({best_row['Net_PnL_Pct']:+.2f}%) [{best_row['Outcome']}]"
    )
    print(
        f"Worst Single Trade                      : {worst_row['Symbol']} ({worst_row['Cycle']}) -> "
        f"Spot {worst_row['Spot_Move_Pct']:+.1f}%, Net Rs {worst_row['Net_PnL_Rs']:+,.0f} ({worst_row['Net_PnL_Pct']:+.2f}%) [{worst_row['Outcome']}]"
    )

    os.makedirs(OUT_DIR, exist_ok=True)
    span_tag = "_".join(args.exp) if args.exp else f"{args.start}_to_{args.end}"
    sl_tag = f"sl{args.sl_pct:g}" if (args.sl_pct and args.sl_pct > 0) else "nosl"
    tag = f"tblfo_{direction.lower()}_{args.universe}_{args.pct:g}pct_{sl_tag}_{span_tag}"
    cycles_csv = os.path.join(OUT_DIR, f"strangle_cycles_{tag}.csv")
    trades_csv = os.path.join(OUT_DIR, f"strangle_trades_{tag}.csv")

    df_cycles.to_csv(cycles_csv, index=False)
    df_trades.to_csv(trades_csv, index=False)
    print(f"\n[Saved] Cycle Summary -> {cycles_csv}")
    print(f"[Saved] All Trades    -> {trades_csv}")


if __name__ == "__main__":
    main()