"""crash_call_sell_tblfo.py - Backtests selling +X% OTM Call (or -X% Put) after an F&O stock
drops >= Y% (Prev Close -> Close) or gains >= Y% (Candle Low -> Close), with corporate-action
filtering, previous-day RSI filter, liquidity/premium floors, T+1 entry, and customizable SL
using stockdata.tblfo.
"""
import os
import warnings
import argparse
import datetime as dt
import numpy as np
import pandas as pd
import mysql.connector

warnings.filterwarnings("ignore", message=".*pandas only supports SQLAlchemy connectable.*")

# ==============================================================================
# 1. TOP-LEVEL CONFIGURABLE PARAMETERS
# ==============================================================================
DEFAULT_MOVE_PCT       = 15.0         # Min move % trigger (Drop: PrevClose->Close | Gain: CandleLow->Close)
DEFAULT_MAX_MOVE_PCT   = 25.0         # Cap move % to filter out splits/bonuses/demergers
DEFAULT_MOVE_DIR       = "BOTH"       # "DROP", "GAIN", or "BOTH"
DEFAULT_OTM_PCT        = 10.0         # Target OTM strike distance % from trigger close
DEFAULT_SIDE           = "AUTO"       # "AUTO" (Sell CE on DROP, Sell PE on GAIN), "CE", or "PE"
DEFAULT_ENTRY_MODE     = "NEXT_OPEN"  # "NEXT_OPEN" (T+1, realistic) or "SAME_CLOSE" (T)
DEFAULT_SL_PCT         = 100.0        # Stop Loss % of premium sold (200 = exit at 3x prem; 0 = disabled)
DEFAULT_MIN_PREM_PCT   = 0.50         # Skip penny options where Prem_Sold < 0.50% of spot
DEFAULT_MIN_OI         = 500.0        # Minimum OI (in contracts/qty) on entry strike
DEFAULT_SLIPPAGE_PCT   = 0.15         # Brokerage/STT/bid-ask slippage % of spot
DEFAULT_MIN_DTE        = 3            # Skip if entry happens < 3 days before expiry
DEFAULT_RSI_PERIOD     = 14           # Wilder's RSI lookback period
DEFAULT_RSI_OVERBOUGHT = 60.0         # Avoid GAIN (Sell PE) trade if Prev_RSI > 60
DEFAULT_RSI_OVERSOLD   = 40.0         # Avoid DROP (Sell CE) trade if Prev_RSI < 40
DEFAULT_START_DATE     = "2026-01-01"
DEFAULT_END_DATE       = "2026-11-23"

BASE_DIR  = r"C:\Users\Hp\Dropbox\AppDev\rcstock"
TRADE_ENV = os.path.join(BASE_DIR, "trade", ".env")
WEB_ENV   = os.path.join(BASE_DIR, "web", ".env")
OUT_DIR   = os.path.join(BASE_DIR, "gemini", "output")

INDEX_SYMBOLS = {
    "NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY", "NIFTYNXT50", "INDIAVIX"
}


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


def compute_wilder_rsi(series: pd.Series, period: int = 14) -> pd.Series:
    """Computes standard Wilder's RSI (matching TradingView) on a price series."""
    delta = series.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)
    avg_gain = gain.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    rsi = 100.0 - (100.0 / (1.0 + rs))
    return rsi.fillna(100.0).where(avg_loss > 0, 100.0).where((avg_gain > 0) | (avg_loss > 0), 50.0)


def run_big_move_option_backtest(
    cn_fo,
    move_pct: float,
    max_move_pct: float,
    move_dir: str,
    otm_pct: float,
    side_mode: str,
    entry_mode: str,
    sl_pct: float,
    spot_sl: bool,
    sl_intraday: bool,
    min_prem_pct: float,
    min_oi: float,
    slippage_pct: float,
    min_dte: int,
    use_rsi_filter: bool,
    rsi_period: int,
    rsi_overbought: float,
    rsi_oversold: float,
    start_str: str,
    end_str: str,
) -> tuple[pd.DataFrame, dict]:
    warmup_days = max(35, rsi_period * 3)
    fetch_start = str(dt.date.fromisoformat(start_str) - dt.timedelta(days=warmup_days))
    combined_reversal_pct = abs(move_pct) + abs(otm_pct)

    sql_fut = """
        SELECT dt, sym, expdt, hgh, low, cls, stlcls, cash, lot
        FROM tblfo
        WHERE opt = 'XX'
          AND dt BETWEEN %s AND %s
          AND expdt >= dt
        ORDER BY sym ASC, dt ASC, expdt ASC
    """
    df_fut = pd.read_sql(sql_fut, cn_fo, params=[fetch_start, end_str])
    if df_fut.empty:
        return pd.DataFrame(), {}

    for col in ["hgh", "low", "cls", "stlcls", "cash", "lot"]:
        df_fut[col] = pd.to_numeric(df_fut[col], errors="coerce").fillna(0.0)
    df_fut["sym"] = df_fut["sym"].str.strip().str.upper()
    df_fut = df_fut[~df_fut["sym"].isin(INDEX_SYMBOLS)].copy()

    df_fut["dt_obj"] = pd.to_datetime(df_fut["dt"]).dt.date
    df_fut["exp_obj"] = pd.to_datetime(df_fut["expdt"]).dt.date
    df_fut["dte"] = (df_fut["exp_obj"] - df_fut["dt_obj"]).apply(lambda d: d.days)
    df_fut["fut_px"] = np.where(df_fut["cls"] > 0, df_fut["cls"], df_fut["stlcls"])
    df_fut["spot"] = np.where(df_fut["cash"] > 0, df_fut["cash"], df_fut["fut_px"])

    # Scale futures low by spot/fut_px ratio so candle low aligns with spot close
    basis_ratio = np.where(df_fut["fut_px"] > 0, df_fut["spot"] / df_fut["fut_px"], 1.0)
    df_fut["adj_low"] = np.where(df_fut["low"] > 0, df_fut["low"] * basis_ratio, df_fut["spot"])

    near_df = (
        df_fut.sort_values(["sym", "dt_obj", "exp_obj"])
        .drop_duplicates(subset=["sym", "dt_obj"], keep="first")
        .copy()
    )

    near_df["prev_spot"] = near_df.groupby("sym")["spot"].shift(1)
    near_df["prev_lot"] = near_df.groupby("sym")["lot"].shift(1)

    # DROP %: Prev Close -> Trigger Close
    near_df["drop_chg_pct"] = ((near_df["spot"] - near_df["prev_spot"]) / near_df["prev_spot"]) * 100.0
    # GAIN %: Candle Low -> Trigger Close
    near_df["gain_from_low_pct"] = np.where(
        near_df["adj_low"] > 0,
        ((near_df["spot"] - near_df["adj_low"]) / near_df["adj_low"]) * 100.0,
        0.0,
    )

    # Wilder's RSI shifted by 1 day -> Previous Day RSI
    near_df["rsi"] = near_df.groupby("sym")["spot"].transform(lambda s: compute_wilder_rsi(s, rsi_period))
    near_df["prev_rsi"] = near_df.groupby("sym")["rsi"].shift(1)

    start_dt = dt.date.fromisoformat(start_str)
    end_dt = dt.date.fromisoformat(end_str)
    min_th = abs(move_pct)
    max_th = abs(max_move_pct)

    in_window = (near_df["dt_obj"] >= start_dt) & (near_df["dt_obj"] <= end_dt) & (near_df["prev_spot"] > 0)
    is_drop = in_window & (near_df["drop_chg_pct"] <= -min_th)
    is_gain = in_window & (near_df["gain_from_low_pct"] >= min_th)

    if move_dir == "DROP":
        raw_triggers = near_df[is_drop].copy()
        raw_triggers["event_type"] = "DROP"
        raw_triggers["trigger_move_pct"] = raw_triggers["drop_chg_pct"]
    elif move_dir == "GAIN":
        raw_triggers = near_df[is_gain].copy()
        raw_triggers["event_type"] = "GAIN"
        raw_triggers["trigger_move_pct"] = raw_triggers["gain_from_low_pct"]
    else:
        raw_triggers = near_df[is_drop | is_gain].copy()
        drop_mag = raw_triggers["drop_chg_pct"].abs()
        gain_mag = raw_triggers["gain_from_low_pct"].abs()
        choose_drop = is_drop.loc[raw_triggers.index] & (~is_gain.loc[raw_triggers.index] | (drop_mag >= gain_mag))
        raw_triggers["event_type"] = np.where(choose_drop, "DROP", "GAIN")
        raw_triggers["trigger_move_pct"] = np.where(
            choose_drop, raw_triggers["drop_chg_pct"], raw_triggers["gain_from_low_pct"]
        )

    stats = {
        "raw_triggers": len(raw_triggers),
        "skipped_corp_action": 0,
        "skipped_rsi": 0,
        "skipped_no_t1": 0,
        "skipped_dte": 0,
        "skipped_liquidity_prem": 0,
    }

    if raw_triggers.empty:
        return pd.DataFrame(), stats

    all_trading_dates = sorted(near_df["dt_obj"].unique())
    date_to_idx = {d: i for i, d in enumerate(all_trading_dates)}
    results = []

    for _, trig in raw_triggers.iterrows():
        sym = trig["sym"]
        trig_dt = trig["dt_obj"]
        prev_close = float(trig["prev_spot"])
        trig_low = float(trig["adj_low"])
        trig_close = float(trig["spot"])
        event_type = trig["event_type"]
        move_val = float(trig["trigger_move_pct"])
        prev_rsi = float(trig["prev_rsi"]) if pd.notna(trig["prev_rsi"]) else np.nan
        lot_t = float(trig["lot"])
        lot_prev = float(trig["prev_lot"]) if pd.notna(trig["prev_lot"]) else lot_t

        # 1. Corporate Action Filter: |move| > max_move_pct OR lot size changed on trigger day
        lot_changed = (lot_prev > 0 and lot_t > 0 and abs(lot_t - lot_prev) / lot_prev > 0.05)
        if abs(move_val) > max_th or lot_changed:
            stats["skipped_corp_action"] += 1
            continue

        # 2. Previous-Day RSI Filter
        if use_rsi_filter and pd.notna(prev_rsi):
            if event_type == "GAIN" and prev_rsi > rsi_overbought:
                stats["skipped_rsi"] += 1
                continue
            if event_type == "DROP" and prev_rsi < rsi_oversold:
                stats["skipped_rsi"] += 1
                continue

        side = ("CE" if event_type == "DROP" else "PE") if side_mode == "AUTO" else side_mode

        # 3. Entry Date Selection (T+1 vs Same-Day Close)
        if entry_mode == "NEXT_OPEN":
            t_idx = date_to_idx.get(trig_dt, -1)
            if t_idx < 0 or t_idx + 1 >= len(all_trading_dates):
                stats["skipped_no_t1"] += 1
                continue
            entry_dt = all_trading_dates[t_idx + 1]
            t1_spot_row = near_df[(near_df["sym"] == sym) & (near_df["dt_obj"] == entry_dt)]
            if t1_spot_row.empty:
                stats["skipped_no_t1"] += 1
                continue
            ref_spot = float(t1_spot_row.iloc[0]["spot"])
        else:
            entry_dt = trig_dt
            ref_spot = trig_close

        sym_contracts = df_fut[
            (df_fut["sym"] == sym) & (df_fut["dt_obj"] == entry_dt) & (df_fut["dte"] >= min_dte)
        ].sort_values("exp_obj")
        if sym_contracts.empty:
            stats["skipped_dte"] += 1
            continue

        chosen_contract = sym_contracts.iloc[0]
        exp_dt = chosen_contract["exp_obj"]
        lot = int(chosen_contract["lot"])
        dte = int(chosen_contract["dte"])
        if lot <= 0 or ref_spot <= 0:
            stats["skipped_dte"] += 1
            continue

        valid_exits = [d for d in all_trading_dates if entry_dt < d <= exp_dt]
        if not valid_exits:
            stats["skipped_dte"] += 1
            continue
        sched_exit_dt = valid_exits[-1]

        path_df = near_df[
            (near_df["sym"] == sym) & (near_df["dt_obj"] > entry_dt) & (near_df["dt_obj"] <= sched_exit_dt)
        ].copy()
        if path_df.empty:
            stats["skipped_dte"] += 1
            continue

        expiry_spot = float(path_df.iloc[-1]["spot"])
        expiry_move_pct = ((expiry_spot - trig_close) / trig_close) * 100.0

        if side == "CE":
            extreme_spot = float(path_df["spot"].max())
            max_adverse_pct = ((extreme_spot - trig_close) / trig_close) * 100.0
            expiry_adverse_pct = expiry_move_pct
        else:
            extreme_spot = float(path_df["spot"].min())
            max_adverse_pct = ((trig_close - extreme_spot) / trig_close) * 100.0
            expiry_adverse_pct = -expiry_move_pct

        regained_target_intra = max_adverse_pct >= combined_reversal_pct
        regained_target_expiry = expiry_adverse_pct >= combined_reversal_pct

        # Fetch entry option chain on entry_dt
        sql_opt = """
            SELECT opt, stk, cls, stlcls, oi, tvol
            FROM tblfo
            WHERE dt = %s AND sym = %s AND expdt = %s AND opt = %s
        """
        opt_df = pd.read_sql(sql_opt, cn_fo, params=[str(entry_dt), sym, str(exp_dt), side])
        if opt_df.empty:
            stats["skipped_liquidity_prem"] += 1
            continue

        for c in ["stk", "cls", "stlcls", "oi", "tvol"]:
            opt_df[c] = pd.to_numeric(opt_df[c], errors="coerce").fillna(0.0)
        opt_df["price"] = np.where(opt_df["cls"] > 0, opt_df["cls"], opt_df["stlcls"])

        if side == "CE":
            target_strike = trig_close * (1.0 + otm_pct / 100.0)
            cands = opt_df[(opt_df["stk"] >= trig_close) & (opt_df["price"] > 0.05) & (opt_df["oi"] >= min_oi)].copy()
        else:
            target_strike = trig_close * (1.0 - otm_pct / 100.0)
            cands = opt_df[(opt_df["stk"] <= trig_close) & (opt_df["price"] > 0.05) & (opt_df["oi"] >= min_oi)].copy()

        if cands.empty:
            stats["skipped_liquidity_prem"] += 1
            continue

        cands["dist"] = (cands["stk"] - target_strike).abs()
        best_opt = cands.sort_values("dist").iloc[0]

        strike = float(best_opt["stk"])
        entry_prem = float(best_opt["price"])
        entry_oi = float(best_opt["oi"])
        prem_pct_spot = (entry_prem / trig_close) * 100.0

        # 4. Minimum Premium Filter
        if prem_pct_spot < min_prem_pct:
            stats["skipped_liquidity_prem"] += 1
            continue

        actual_otm_pct = (
            ((strike - trig_close) / trig_close * 100.0)
            if side == "CE"
            else ((trig_close - strike) / trig_close * 100.0)
        )

        # Fetch daily path of option & underlying spot from entry_dt+1 to sched_exit_dt
        sql_path_opt = """
            SELECT dt, hgh, cls, stlcls, tvol
            FROM tblfo
            WHERE dt > %s AND dt <= %s AND sym = %s AND expdt = %s AND opt = %s AND stk = %s
            ORDER BY dt ASC
        """
        opt_path = pd.read_sql(
            sql_path_opt, cn_fo, params=[str(entry_dt), str(sched_exit_dt), sym, str(exp_dt), side, strike]
        )
        for c in ["hgh", "cls", "stlcls", "tvol"]:
            if not opt_path.empty:
                opt_path[c] = pd.to_numeric(opt_path[c], errors="coerce").fillna(0.0)

        spot_map = dict(zip(path_df["dt_obj"], path_df["spot"]))

        sl_trigger_px = entry_prem * (1.0 + sl_pct / 100.0) if sl_pct > 0 else float("inf")
        sl_hit = False
        actual_exit_dt = sched_exit_dt
        exit_opt_px = None
        remark = ""

        # Check day-by-day if SL is triggered
        if not opt_path.empty and (sl_pct > 0 or spot_sl):
            for _, row in opt_path.iterrows():
                row_dt = pd.to_datetime(row["dt"]).date()
                eod_px = float(row["cls"]) if row["cls"] > 0 else float(row["stlcls"])
                high_px = float(row["hgh"]) if (sl_intraday and row["tvol"] > 0 and row["hgh"] > 0) else eod_px
                day_spot = float(spot_map.get(row_dt, 0.0))

                opt_sl_hit = (sl_pct > 0) and (high_px >= sl_trigger_px)
                spot_sl_hit = spot_sl and day_spot > 0 and (
                    (side == "CE" and day_spot >= strike) or (side == "PE" and day_spot <= strike)
                )

                if opt_sl_hit or spot_sl_hit:
                    sl_hit = True
                    actual_exit_dt = row_dt
                    if opt_sl_hit:
                        exit_opt_px = max(sl_trigger_px, eod_px) if not sl_intraday else sl_trigger_px
                        remark = f"Prem SL on {row_dt} (Px {high_px:.2f} >= {sl_trigger_px:.2f})"
                    else:
                        exit_opt_px = eod_px
                        remark = f"Spot SL on {row_dt} (Spot {day_spot:.2f} breached {strike:.2f})"
                    break

        strike_breached = (expiry_spot > strike) if side == "CE" else (expiry_spot < strike)

        if exit_opt_px is None:
            if sched_exit_dt >= exp_dt:
                exit_opt_px = max(0.0, expiry_spot - strike) if side == "CE" else max(0.0, strike - expiry_spot)
            elif not opt_path.empty:
                last_row = opt_path.iloc[-1]
                exit_opt_px = float(last_row["cls"]) if last_row["cls"] > 0 else float(last_row["stlcls"])
            else:
                exit_opt_px = max(0.0, expiry_spot - strike) if side == "CE" else max(0.0, strike - expiry_spot)

            if sl_pct <= 0 and not spot_sl:
                remark = "Held to Expiry (SL Off - ITM Breach)" if strike_breached else "Held to Expiry (SL Off - Clean)"
            else:
                remark = "Held to Expiry (ITM Breach)" if strike_breached else "Held to Expiry (Clean)"

        # Calculate No-SL exit price for comparison
        if sched_exit_dt >= exp_dt:
            nosl_exit_px = max(0.0, expiry_spot - strike) if side == "CE" else max(0.0, strike - expiry_spot)
        elif not opt_path.empty:
            last_row = opt_path.iloc[-1]
            nosl_exit_px = float(last_row["cls"]) if last_row["cls"] > 0 else float(last_row["stlcls"])
        else:
            nosl_exit_px = max(0.0, expiry_spot - strike) if side == "CE" else max(0.0, strike - expiry_spot)

        slippage_pts = trig_close * (slippage_pct / 100.0)
        net_pts = entry_prem - exit_opt_px - slippage_pts
        net_rs = net_pts * lot
        net_pct_spot = (net_pts / trig_close) * 100.0
        nosl_net_rs = (entry_prem - nosl_exit_px - slippage_pts) * lot

        results.append({
            "Trigger_Date": str(trig_dt),
            "Entry_Date": str(entry_dt),
            "Exit_Date": str(actual_exit_dt),
            "Expiry_Date": str(sched_exit_dt),
            "DTE": dte,
            "Symbol": sym,
            "Event": event_type,
            "Prev_RSI": round(prev_rsi, 1) if pd.notna(prev_rsi) else np.nan,
            "Lot": lot,
            "Entry_OI": int(entry_oi),
            "Prev_Close": round(prev_close, 2),
            "Candle_Low": round(trig_low, 2),
            "Trigger_Close": round(trig_close, 2),
            "Move_Pct": round(move_val, 2),
            "Side": f"SELL {side}",
            "Strike": strike,
            "Actual_OTM_Pct": round(actual_otm_pct, 2),
            "Prem_Sold": round(entry_prem, 2),
            "Prem_Pct_Spot": round(prem_pct_spot, 2),
            "SL_Trigger_Px": round(sl_trigger_px, 2) if sl_pct > 0 else np.nan,
            "SL_Hit": sl_hit,
            "Prem_Rs_Lot": round(entry_prem * lot, 0),
            "Expiry_Spot": round(expiry_spot, 2),
            "Expiry_Move_Pct": round(expiry_move_pct, 2),
            "Max_Adverse_Pct": round(max_adverse_pct, 2),
            "Target_Rev_Pct": round(combined_reversal_pct, 2),
            "Regained_Target_Expiry": regained_target_expiry,
            "Regained_Target_Intra": regained_target_intra,
            "Strike_Breached": strike_breached,
            "Exit_Opt_Px": round(exit_opt_px, 2),
            "Net_PnL_Pct": round(net_pct_spot, 2),
            "Net_PnL_Rs": round(net_rs, 0),
            "NoSL_PnL_Rs": round(nosl_net_rs, 0),
            "Result": "LOSS" if net_rs < 0 else "WIN",
            "Remark": remark,
        })

    return pd.DataFrame(results), stats


def print_block_summary(title: str, sub_df: pd.DataFrame, move_pct: float, otm_pct: float, sl_label: str):
    if sub_df.empty:
        return
    combined_rev = abs(move_pct) + abs(otm_pct)
    total = len(sub_df)
    wins = (sub_df["Result"] == "WIN").sum()
    losses = (sub_df["Result"] == "LOSS").sum()
    sl_hits = sub_df["SL_Hit"].sum()
    breaches = sub_df["Strike_Breached"].sum()
    reg_target_exp = sub_df["Regained_Target_Expiry"].sum()
    reg_target_intra = sub_df["Regained_Target_Intra"].sum()
    total_prem_rs = sub_df["Prem_Rs_Lot"].sum()
    total_net_rs = sub_df["Net_PnL_Rs"].sum()
    total_nosl_rs = sub_df["NoSL_PnL_Rs"].sum()
    max_loss_sl = sub_df["Net_PnL_Rs"].min()
    max_loss_nosl = sub_df["NoSL_PnL_Rs"].min()
    avg_net_pct = sub_df["Net_PnL_Pct"].mean()

    print(f"\n--- {title} ---")
    print(f"Valid Trades Executed                           : {total}")
    print(f"Adverse Reversal >= {combined_rev:g}% at Expiry Close       : {reg_target_exp} / {total} ({reg_target_exp/total*100:.1f}%)")
    print(f"Adverse Reversal >= {combined_rev:g}% Intra-Expiry          : {reg_target_intra} / {total} ({reg_target_intra/total*100:.1f}%)")
    print(f"Strike Breached at Expiry                       : {breaches} / {total} ({breaches/total*100:.1f}%)")
    print(f"Stop Loss Triggered ({sl_label})          : {sl_hits} / {total} ({sl_hits/total*100:.1f}%)")
    print(f"Net Winning Trades / Net Losing Trades          : {wins} Wins | {losses} Losses (Win Rate: {wins/total*100:.1f}%)")
    print(f"Total Gross Option Premium Collected (1 Lot)    : Rs {total_prem_rs:,.0f}")
    print(f"Total Net P&L WITH SL (1 Lot)                   : Rs {total_net_rs:+,.0f}  (Worst Trade: Rs {max_loss_sl:+,.0f})")
    print(f"Total Net P&L WITHOUT SL (1 Lot)                : Rs {total_nosl_rs:+,.0f}  (Worst Trade: Rs {max_loss_nosl:+,.0f})")
    print(f"SL Impact on Net P&L                            : Rs {total_net_rs - total_nosl_rs:+,.0f}")
    print(f"Average Net Return per Trade (% of Spot)        : {avg_net_pct:+.2f}%")


def main():
    parser = argparse.ArgumentParser(description="Backtest selling OTM Call/Put after single-day F&O drop/gain.")
    parser.add_argument("--move", "--drop", dest="move", type=float, default=DEFAULT_MOVE_PCT, help="Min %% move trigger (default: 10.0)")
    parser.add_argument("--max-move", type=float, default=DEFAULT_MAX_MOVE_PCT, help="Max %% move to exclude splits/bonuses (default: 25.0)")
    parser.add_argument("--dir", choices=["DROP", "GAIN", "BOTH"], default=DEFAULT_MOVE_DIR, help="Trigger direction: DROP, GAIN, or BOTH (default: BOTH)")
    parser.add_argument("--pct", type=float, default=DEFAULT_OTM_PCT, help="Target OTM strike distance %% (default: 10.0)")
    parser.add_argument("--side", choices=["AUTO", "CE", "PE"], default=DEFAULT_SIDE, help="Option side: AUTO, CE, or PE (default: AUTO)")
    parser.add_argument("--entry", choices=["NEXT_OPEN", "SAME_CLOSE"], default=DEFAULT_ENTRY_MODE, help="Entry timing: NEXT_OPEN (T+1) or SAME_CLOSE (T) (default: NEXT_OPEN)")
    parser.add_argument("--sl", type=float, default=DEFAULT_SL_PCT, help="Stop loss %% of premium sold (default: 200; 0 = disabled)")
    parser.add_argument("--spot-sl", action="store_true", help="Also stop out if EOD spot breaches the sold strike")
    parser.add_argument("--sl-intraday", action="store_true", help="Check option daily high (hgh) for SL instead of EOD close (cls)")
    parser.add_argument("--min-prem-pct", type=float, default=DEFAULT_MIN_PREM_PCT, help="Min option premium as %% of spot (default: 0.50)")
    parser.add_argument("--min-oi", type=float, default=DEFAULT_MIN_OI, help="Minimum OI on strike (default: 500)")
    parser.add_argument("--slippage-pct", type=float, default=DEFAULT_SLIPPAGE_PCT, help="Costs + spread slippage %% of spot (default: 0.15)")
    parser.add_argument("--min-dte", type=int, default=DEFAULT_MIN_DTE, help="Minimum DTE to enter current expiry (default: 3)")
    parser.add_argument("--rsi-period", type=int, default=DEFAULT_RSI_PERIOD, help="Wilder RSI lookback period (default: 14)")
    parser.add_argument("--rsi-overbought", type=float, default=DEFAULT_RSI_OVERBOUGHT, help="Avoid GAIN trade if Prev_RSI > value (default: 60.0)")
    parser.add_argument("--rsi-oversold", type=float, default=DEFAULT_RSI_OVERSOLD, help="Avoid DROP trade if Prev_RSI < value (default: 40.0)")
    parser.add_argument("--no-rsi-filter", action="store_true", help="Disable the Prev_RSI filter")
    parser.add_argument("--start", type=str, default=DEFAULT_START_DATE, help="Start date YYYY-MM-DD (default: 2026-01-01)")
    parser.add_argument("--end", type=str, default=DEFAULT_END_DATE, help="End date YYYY-MM-DD (default: 2026-11-23)")
    args = parser.parse_args()

    use_rsi = not args.no_rsi_filter

    cn_fo = get_stockdata_conn()
    try:
        df, stats = run_big_move_option_backtest(
            cn_fo=cn_fo,
            move_pct=args.move,
            max_move_pct=args.max_move,
            move_dir=args.dir,
            otm_pct=args.pct,
            side_mode=args.side,
            entry_mode=args.entry,
            sl_pct=args.sl,
            spot_sl=args.spot_sl,
            sl_intraday=args.sl_intraday,
            min_prem_pct=args.min_prem_pct,
            min_oi=args.min_oi,
            slippage_pct=args.slippage_pct,
            min_dte=args.min_dte,
            use_rsi_filter=use_rsi,
            rsi_period=args.rsi_period,
            rsi_overbought=args.rsi_overbought,
            rsi_oversold=args.rsi_oversold,
            start_str=args.start,
            end_str=args.end,
        )
    finally:
        cn_fo.close()

    sl_parts = []
    if args.sl > 0:
        sl_parts.append(f"Prem SL {args.sl:g}% ({'High' if args.sl_intraday else 'EOD'})")
    if args.spot_sl:
        sl_parts.append("Spot Strike SL")
    sl_label = " + ".join(sl_parts) if sl_parts else "NO SL"

    rsi_label = (
        f"RSI({args.rsi_period}) [Avoid GAIN>{args.rsi_overbought:g}, DROP<{args.rsi_oversold:g}]"
        if use_rsi
        else "RSI Filter: OFF"
    )

    print("\n" + "=" * 185)
    print(
        f" F&O {args.move:g}%-{args.max_move:g}% {args.dir} [Drop: PrevCls->Cls | Gain: Low->Cls] -> "
        f"SELL {args.pct:g}% OTM ({args.side}) | Entry: {args.entry} | {sl_label} | {rsi_label}"
    )
    print(
        f" Filters -> MinPrem: {args.min_prem_pct:g}% | MinOI: {args.min_oi:g} | "
        f"MinDTE: {args.min_dte} | Slip: {args.slippage_pct:g}% | Period: {args.start} -> {args.end}"
    )
    print("=" * 185)

    if stats:
        print(
            f"[Filter Audit] Raw Triggers: {stats['raw_triggers']} | "
            f"Skipped Corp Action: {stats['skipped_corp_action']} | "
            f"Skipped RSI: {stats['skipped_rsi']} | "
            f"Skipped Low Prem/OI: {stats['skipped_liquidity_prem']} | "
            f"Skipped DTE/T+1: {stats['skipped_dte'] + stats['skipped_no_t1']} | "
            f"Executed: {len(df)}"
        )

    if df.empty:
        print("No valid trades passed all realism, RSI & liquidity filters.")
        return

    cols = [
        "Trigger_Date", "Entry_Date", "Exit_Date", "Symbol", "Event", "Prev_RSI", "Candle_Low",
        "Trigger_Close", "Move_Pct", "Side", "Strike", "Prem_Sold", "Prem_Pct_Spot",
        "SL_Trigger_Px", "Exit_Opt_Px", "Net_PnL_Rs", "NoSL_PnL_Rs", "Result", "Remark"
    ]
    print(df[cols].to_string(index=False))

    print_block_summary(f"OVERALL SUMMARY ({args.dir} | {args.entry})", df, args.move, args.pct, sl_label)
    if args.dir == "BOTH":
        print_block_summary("DROP EVENTS ONLY (SELL CE)", df[df["Event"] == "DROP"], args.move, args.pct, sl_label)
        print_block_summary("GAIN EVENTS ONLY (SELL PE)", df[df["Event"] == "GAIN"], args.move, args.pct, sl_label)

    losses = (df["Result"] == "LOSS").sum()
    if losses > 0:
        print("\n--- LOSING TRADES DETAIL ---")
        print(df[df["Result"] == "LOSS"][cols].to_string(index=False))

    os.makedirs(OUT_DIR, exist_ok=True)
    rsi_tag = f"rsi{args.rsi_oversold:g}_{args.rsi_overbought:g}" if use_rsi else "norsi"
    out_csv = os.path.join(
        OUT_DIR,
        f"realistic_{args.dir.lower()}_{args.move:g}to{args.max_move:g}pct_{args.entry.lower()}_{rsi_tag}_sl{args.sl:g}_{args.start}_to_{args.end}.csv"
    )
    df.to_csv(out_csv, index=False)
    print(f"\n[Saved] Full trade log -> {out_csv}")


if __name__ == "__main__":
    main()