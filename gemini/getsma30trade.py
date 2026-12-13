"""getsma30trade.py - 30 SMA + RSI + Volume Trend Strategy Scanner & Trade Tracker.

Implements SMA30-Rules.txt:
  1. Regime Classification (Bull / Bear / No-Trade)
  2. Ranked Entry Detection (Type A Pullback > Type B Breakout > Type C Reversal)
  3. Full Trade Lifecycle Simulation (Initial Stop, Add-ons, 3-Tier Exits, Time Stop)
  4. Live Status, Current P&L (%, Points, R-Multiple), Dynamic SL, and 3R Target
  5. Optional Annotated Candlestick Chart for runprg.py PDF consolidation

Usage:
    python getsma30trade.py RELIANCE
    python getsma30trade.py RELIANCE --from 2026-01-01 --to 2026-12-06
    python runprg.py getsma30trade.py --universe NIFTY50 --from 2026-01-01 --only-triggered
"""
import argparse
import os
import sys
import warnings
import mysql.connector
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import mplfinance as mpf

warnings.filterwarnings("ignore", message=".*pandas only supports SQLAlchemy.*")

# ==============================================================================
# 1. CONFIGURATION PARAMETERS
# ==============================================================================
SMA_PERIOD = 30
RSI_PERIOD = 14
VOL_AVG_PERIOD = 20

# Position Sizing & Risk Defaults (Step 6)
CAPITAL = 1_000_000.0         # Default ₹10,00,000
RISK_PCT = 0.0075             # 0.75% risk per trade
TARGET_R_MULTIPLE = 3.0       # Payoff target: 3R+

# Charting (for runprg.py PDF consolidation)
SAVE_CHART = True
CHART_LOOKBACK_BARS = 140
DPI = 150

# Paths (Aligned with genchart.py / runprg.py)
BASE_DIR = r"C:\Users\Hp\Dropbox\AppDev\rcstock"
MARKET_ENV = os.path.join(BASE_DIR, "market", ".env")
DATA_DIR = r"C:\Users\Hp\ramsc-od\OneDrive\Data"
CHART_OUTPUT_DIR = os.path.join(DATA_DIR, "output", "chart")


# ==============================================================================
# 2. DATABASE CONNECTION & DATA LOADING (From genchart.py)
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
        SELECT security_id, symbol, name, sec_type
        FROM security
        WHERE symbol = %s AND active = 1
        ORDER BY CASE WHEN sec_type = 'EQ' THEN 0 ELSE 1 END
        LIMIT 1
    """
    df = pd.read_sql(sql, cn, params=[symbol])
    if df.empty:
        raise ValueError(f"Active symbol '{symbol}' not found in rcstock.security")
    return df.iloc[0].to_dict()


def fetch_daily_ohlcv(cn, security_id: int, to_date: str | None) -> pd.DataFrame:
    where_clauses = ["security_id = %s"]
    params: list = [security_id]
    if to_date and to_date.strip():
        where_clauses.append("trade_date <= %s")
        params.append(to_date.strip())

    sql = f"""
        SELECT trade_date, open, high, low, close, volume
        FROM price_daily
        WHERE {' AND '.join(where_clauses)}
        ORDER BY trade_date ASC
    """
    df = pd.read_sql(sql, cn, params=params)
    if df.empty:
        return df

    df["trade_date"] = pd.to_datetime(df["trade_date"])
    df.set_index("trade_date", inplace=True)
    for col in ["open", "high", "low", "close", "volume"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["volume"] = df["volume"].fillna(0)
    return df


# ==============================================================================
# 3. INDICATORS & REGIME CLASSIFICATION (Step 1)
# ==============================================================================
def compute_rsi(series: pd.Series, length: int = 14) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / length, min_periods=length, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / length, min_periods=length, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return 100.0 - (100.0 / (1.0 + rs))


def add_strategy_indicators(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["SMA30"] = out["close"].rolling(window=SMA_PERIOD).mean()
    out["SMA30_10AGO"] = out["SMA30"].shift(10)
    out["RSI"] = compute_rsi(out["close"], length=RSI_PERIOD)
    out["VOL_AVG20"] = out["volume"].rolling(window=VOL_AVG_PERIOD).mean()
    out["VOL_RATIO"] = out["volume"] / out["VOL_AVG20"].replace(0, np.nan)

    # 20-bar highs/lows & RSI extremes
    out["HIGH_20"] = out["high"].rolling(window=20).max().shift(1)
    out["LOW_20"] = out["low"].rolling(window=20).min().shift(1)
    out["RSI_MIN_20"] = out["RSI"].rolling(window=20).min()
    out["RSI_MAX_20"] = out["RSI"].rolling(window=20).max()

    # SMA cross count in last 20 bars (whipsaw filter)
    above_sma = (out["close"] > out["SMA30"]).astype(int)
    crosses = above_sma.diff().abs().fillna(0)
    out["SMA_CROSS_20"] = crosses.rolling(window=20).sum()

    # Distance to SMA (%)
    out["DIST_SMA_PCT"] = (out["close"] - out["SMA30"]) / out["SMA30"] * 100.0

    # Regime classification
    regimes = []
    for _, row in out.iterrows():
        if pd.isna(row["SMA30"]) or pd.isna(row["SMA30_10AGO"]) or pd.isna(row["RSI"]):
            regimes.append("NO_TRADE")
            continue

        sma_slope_pct = (row["SMA30"] - row["SMA30_10AGO"]) / row["SMA30_10AGO"] * 100.0
        whipsaw = row["SMA_CROSS_20"] >= 3
        flat_sma = abs(sma_slope_pct) < 0.25

        if whipsaw or flat_sma:
            regimes.append("NO_TRADE")
        elif row["close"] > row["SMA30"] and row["SMA30"] > row["SMA30_10AGO"] and row["RSI_MIN_20"] >= 40:
            regimes.append("BULL")
        elif row["close"] < row["SMA30"] and row["SMA30"] < row["SMA30_10AGO"] and row["RSI_MAX_20"] <= 60:
            regimes.append("BEAR")
        else:
            regimes.append("NO_TRADE")

    out["REGIME"] = regimes
    return out


# ==============================================================================
# 4. ENTRY DETECTION (Step 2 - Ranked A > B > C) & LIFECYCLE SIMULATION
# ==============================================================================
def detect_entries(df: pd.DataFrame, start_idx: int) -> list[dict]:
    """Scans [start_idx .. len(df)-1] for Type A, B, C entries (Long & Short)."""
    candidates = []

    for i in range(max(start_idx, 35), len(df)):
        row = df.iloc[i]
        prev = df.iloc[i - 1]
        win5 = df.iloc[i - 5 : i + 1]
        win10 = df.iloc[i - 10 : i + 1]

        if pd.isna(row["SMA30"]) or pd.isna(row["RSI"]) or pd.isna(row["VOL_RATIO"]):
            continue

        regime = row["REGIME"]
        close = float(row["close"])
        sma = float(row["SMA30"])
        rsi = float(row["RSI"])
        vol_ratio = float(row["VOL_RATIO"])

        # --- LONG ENTRIES ---
        # Type A: Pullback (Rank 1)
        if (
            regime == "BULL"
            and -1.5 <= row["DIST_SMA_PCT"] <= 2.5
            and 40 <= rsi <= 55
            and row["RSI_MIN_20"] >= 40
            and prev["VOL_RATIO"] <= 0.85
            and close > float(prev["high"])
        ):
            sl = min(float(win5["low"].min()), sma) * 0.998
            candidates.append({
                "idx": i, "date": df.index[i], "rank": 1, "type": "Type A (Pullback)",
                "bias": "LONG", "entry": close, "init_sl": round(sl, 2),
                "size_mult": 1.0, "rsi": round(rsi, 1), "vol_ratio": round(vol_ratio, 2)
            })
            continue

        # Type B: Breakout (Rank 2)
        if (
            not pd.isna(row["HIGH_20"])
            and close > float(row["HIGH_20"])
            and vol_ratio >= 1.5
            and rsi > 60
            and sma >= float(row["SMA30_10AGO"])
        ):
            sl = min(float(row["low"]), sma) * 0.998
            candidates.append({
                "idx": i, "date": df.index[i], "rank": 2, "type": "Type B (Breakout)",
                "bias": "LONG", "entry": close, "init_sl": round(sl, 2),
                "size_mult": 0.5, "rsi": round(rsi, 1), "vol_ratio": round(vol_ratio, 2)
            })
            continue

        # Type C: Reversal (Rank 3)
        rsi_min_10 = float(win10["RSI"].iloc[:-1].min())
        if (
            rsi_min_10 < 35
            and rsi > 50
            and float(prev["RSI"]) <= 50
            and close > sma
            and vol_ratio >= 1.0
        ):
            sl = float(win10["low"].min()) * 0.998
            candidates.append({
                "idx": i, "date": df.index[i], "rank": 3, "type": "Type C (Reversal)",
                "bias": "LONG", "entry": close, "init_sl": round(sl, 2),
                "size_mult": 0.5, "rsi": round(rsi, 1), "vol_ratio": round(vol_ratio, 2)
            })
            continue

        # --- SHORT ENTRIES (Mirrored) ---
        # Type A Short: Pullback to falling SMA
        if (
            regime == "BEAR"
            and -2.5 <= row["DIST_SMA_PCT"] <= 1.5
            and 45 <= rsi <= 60
            and row["RSI_MAX_20"] <= 60
            and prev["VOL_RATIO"] <= 0.85
            and close < float(prev["low"])
        ):
            sl = max(float(win5["high"].max()), sma) * 1.002
            candidates.append({
                "idx": i, "date": df.index[i], "rank": 1, "type": "Type A (Pullback)",
                "bias": "SHORT", "entry": close, "init_sl": round(sl, 2),
                "size_mult": 1.0, "rsi": round(rsi, 1), "vol_ratio": round(vol_ratio, 2)
            })
            continue

        # Type B Short: Breakdown
        if (
            not pd.isna(row["LOW_20"])
            and close < float(row["LOW_20"])
            and vol_ratio >= 1.5
            and rsi < 40
            and sma <= float(row["SMA30_10AGO"])
        ):
            sl = max(float(row["high"]), sma) * 1.002
            candidates.append({
                "idx": i, "date": df.index[i], "rank": 2, "type": "Type B (Breakout)",
                "bias": "SHORT", "entry": close, "init_sl": round(sl, 2),
                "size_mult": 0.5, "rsi": round(rsi, 1), "vol_ratio": round(vol_ratio, 2)
            })

    return candidates


def simulate_trade(df: pd.DataFrame, trade: dict) -> dict:
    """Simulates trade forward from entry_idx to latest bar applying Steps 3, 4, 5."""
    i0 = trade["idx"]
    bias = trade["bias"]
    entry = trade["entry"]
    sl = trade["init_sl"]
    risk_per_share = abs(entry - sl)
    if risk_per_share <= 0:
        risk_per_share = entry * 0.02

    target = entry + TARGET_R_MULTIPLE * risk_per_share if bias == "LONG" else entry - TARGET_R_MULTIPLE * risk_per_share
    status = "OPEN"
    exit_date = None
    exit_price = None
    exit_reason = ""
    adds = 0
    warning_tier = ""

    for j in range(i0 + 1, len(df)):
        bar = df.iloc[j]
        prev = df.iloc[j - 1]
        c = float(bar["close"])
        h = float(bar["high"])
        l = float(bar["low"])
        sma = float(bar["SMA30"])
        rsi = float(bar["RSI"])
        vol_r = float(bar["VOL_RATIO"]) if not pd.isna(bar["VOL_RATIO"]) else 1.0
        bars_held = j - i0

        if bias == "LONG":
            # Stop Loss hit
            if l <= sl:
                status = "CLOSED (SL)"
                exit_date = df.index[j]
                exit_price = sl
                exit_reason = "Stop Loss hit"
                break

            # Tier 3 Full Exit: close below SMA with RSI < 45, OR 2 consecutive closes below SMA
            if (c < sma and rsi < 45) or (c < sma and float(prev["close"]) < float(prev["SMA30"])):
                status = "CLOSED (EXIT)"
                exit_date = df.index[j]
                exit_price = c
                exit_reason = "Tier 3 Full Exit (SMA/RSI)"
                break

            # Time Stop: < 1R in 18 sessions & flat SMA
            curr_r = (c - entry) / risk_per_share
            sma_flat = abs(sma - float(bar["SMA30_10AGO"])) / sma < 0.0025
            if bars_held >= 18 and curr_r < 1.0 and sma_flat:
                status = "CLOSED (TIME)"
                exit_date = df.index[j]
                exit_price = c
                exit_reason = "Time Stop (<1R & flat SMA)"
                break

            # Tier 2 Climax: RSI > 85, 2x vol, close in bottom 1/3 of bar
            bar_range = h - l
            if rsi > 85 and vol_r >= 2.0 and bar_range > 0 and (c - l) / bar_range <= 0.33:
                warning_tier = "Tier 2 Climax (Sell 1/2)"

            # Add-on check (max 2): >= +1R, near SMA, RSI 40-55, dry volume
            if adds < 2 and curr_r >= 1.0 and -1.0 <= bar["DIST_SMA_PCT"] <= 3.0 and 40 <= rsi <= 55 and vol_r <= 0.85:
                adds += 1
                new_sl = min(l, sma) * 0.998
                if new_sl > sl:
                    sl = round(new_sl, 2)

        else:  # SHORT
            if h >= sl:
                status = "CLOSED (SL)"
                exit_date = df.index[j]
                exit_price = sl
                exit_reason = "Stop Loss hit"
                break

            if (c > sma and rsi > 55) or (c > sma and float(prev["close"]) > float(prev["SMA30"])):
                status = "CLOSED (EXIT)"
                exit_date = df.index[j]
                exit_price = c
                exit_reason = "Tier 3 Full Exit (SMA/RSI)"
                break

            curr_r = (entry - c) / risk_per_share
            sma_flat = abs(sma - float(bar["SMA30_10AGO"])) / sma < 0.0025
            if bars_held >= 18 and curr_r < 1.0 and sma_flat:
                status = "CLOSED (TIME)"
                exit_date = df.index[j]
                exit_price = c
                exit_reason = "Time Stop (<1R & flat SMA)"
                break

            if adds < 2 and curr_r >= 1.0 and -3.0 <= bar["DIST_SMA_PCT"] <= 1.0 and 45 <= rsi <= 60 and vol_r <= 0.85:
                adds += 1
                new_sl = max(h, sma) * 1.002
                if new_sl < sl:
                    sl = round(new_sl, 2)

    last_close = float(df["close"].iloc[-1])
    ref_price = exit_price if exit_price is not None else last_close
    pl_pts = (ref_price - entry) if bias == "LONG" else (entry - ref_price)
    pl_pct = (pl_pts / entry) * 100.0
    pl_r = pl_pts / risk_per_share

    # Position Sizing (Step 6)
    qty = int((CAPITAL * RISK_PCT * trade["size_mult"]) / risk_per_share)

    return {
        **trade,
        "status": status,
        "curr_sl": round(sl, 2),
        "target": round(target, 2),
        "last_close": round(last_close, 2),
        "pl_pts": round(pl_pts, 2),
        "pl_pct": round(pl_pct, 2),
        "pl_r": round(pl_r, 2),
        "adds": adds,
        "qty": qty,
        "exit_date": exit_date.strftime("%Y-%m-%d") if exit_date else "",
        "exit_reason": exit_reason or warning_tier,
    }


def pick_best_trade(simulated_trades: list[dict]) -> dict | None:
    """Ranks trades: 1) OPEN over CLOSED, 2) Best Rank (A > B > C), 3) Latest Date."""
    if not simulated_trades:
        return None
    return sorted(
        simulated_trades,
        key=lambda t: (
            0 if t["status"] == "OPEN" else 1,
            t["rank"],
            -t["idx"],
        ),
    )[0]


# ==============================================================================
# 5. ANNOTATED CHART GENERATOR (For runprg.py PDF)
# ==============================================================================
def save_trade_chart(df: pd.DataFrame, symbol: str, trade: dict) -> str:
    df_plot = df.tail(CHART_LOOKBACK_BARS).copy()
    addplots = [
        mpf.make_addplot(df_plot["SMA30"], color="#1f77b4", width=1.5),
        mpf.make_addplot(df_plot["RSI"], panel=2, color="#2ca02c", width=1.2, ylabel="RSI(14)", ylim=(0, 100)),
        mpf.make_addplot(pd.Series(70, index=df_plot.index), panel=2, color="#d62728", linestyle="--", width=0.7),
        mpf.make_addplot(pd.Series(40, index=df_plot.index), panel=2, color="#17becf", linestyle="--", width=0.7),
    ]

    hlines = dict(
        hlines=[trade["entry"], trade["curr_sl"], trade["target"]],
        colors=["#1f77b4", "#d62728", "#2ca02c"],
        linestyle=["--", "-", "-."],
        linewidths=[1.0, 1.2, 1.2],
    )

    os.makedirs(CHART_OUTPUT_DIR, exist_ok=True)
    safe_sym = symbol.replace(" ", "_").replace("&", "AND").replace("/", "_")
    out_path = os.path.join(CHART_OUTPUT_DIR, f"{safe_sym}_SMA30_TRADE.png")

    title = (
        f"{symbol} | {trade['type']} ({trade['bias']}) | "
        f"Entry: {trade['entry']:.2f} | SL: {trade['curr_sl']:.2f} | "
        f"Target: {trade['target']:.2f} | P&L: {trade['pl_pct']:+.2f}% ({trade['pl_r']:+.2f}R)"
    )

    mpf.plot(
        df_plot,
        type="candle",
        style="yahoo",
        title=title,
        volume=True,
        panel_ratios=(6, 2, 2),
        addplot=addplots,
        hlines=hlines,
        figratio=(16, 9),
        figscale=1.2,
        datetime_format="%d-%b-%y",
        savefig=dict(fname=out_path, dpi=DPI, bbox_inches="tight"),
    )
    return out_path


# ==============================================================================
# 6. PUBLIC CALLABLE INTERFACE (FOR runprg.py)
# ==============================================================================
def analyze_symbol(
    cn,
    symbol: str,
    as_of_date: str | None = None,
    from_date: str | None = None,
    to_date: str | None = None,
    period: str | None = None,
) -> list[dict]:
    eff_to = to_date or as_of_date or ""
    meta = get_security_meta(cn, symbol)
    df = fetch_daily_ohlcv(cn, int(meta["security_id"]), eff_to)

    if df.empty or len(df) < 40:
        return [{
            "Symbol": meta["symbol"], "Timeframe": "D", "Bar_Date": "",
            "Triggered_Count": 0, "Pattern": "None", "Summary": "Insufficient data",
        }]

    df = add_strategy_indicators(df)
    last_bar = df.iloc[-1]
    last_date_str = df.index[-1].strftime("%Y-%m-%d")

    if from_date and from_date.strip():
        mask = df.index >= pd.to_datetime(from_date.strip())
        start_idx = int(np.argmax(mask)) if mask.any() else len(df)
    else:
        start_idx = max(35, len(df) - 60)

    entries = detect_entries(df, start_idx)
    simulated = [simulate_trade(df, e) for e in entries]
    best = pick_best_trade(simulated)

    if not best:
        return [{
            "Symbol": meta["symbol"],
            "Timeframe": "D",
            "Bar_Date": last_date_str,
            "Trigger_Date": "",
            "Pattern": "None",
            "Bias": last_bar["REGIME"],
            "Close": round(float(last_bar["close"]), 2),
            "Stop_Loss": np.nan,
            "Target": np.nan,
            "Vol_Ratio": round(float(last_bar["VOL_RATIO"]), 2) if not pd.isna(last_bar["VOL_RATIO"]) else np.nan,
            "Chart_File": "",
            "Triggered_Count": 0,
            "Summary": f"Regime: {last_bar['REGIME']} | No A/B/C entry in range",
        }]

    chart_file = save_trade_chart(df, meta["symbol"], best) if SAVE_CHART else ""
    trig_str = best["date"].strftime("%Y-%m-%d")

    return [{
        "Symbol": meta["symbol"],
        "Timeframe": "D",
        "Bar_Date": last_date_str,
        "Trigger_Date": trig_str,
        "Pattern": best["type"],
        "Bias": best["bias"],
        "Status": best["status"],
        "Close": best["last_close"],
        "Entry_Price": best["entry"],
        "Stop_Loss": best["curr_sl"],
        "Target": best["target"],
        "PL_Pct": best["pl_pct"],
        "PL_R": best["pl_r"],
        "Qty": best["qty"],
        "Adds": best["adds"],
        "Vol_Ratio": best["vol_ratio"],
        "Chart_File": chart_file,
        "Triggered_Count": 1 if best["status"] == "OPEN" else 0,
        "Summary": (
            f"{best['status']} | Entry {best['entry']:.2f} ({trig_str}) | "
            f"SL {best['curr_sl']:.2f} | Tgt {best['target']:.2f} | "
            f"P&L {best['pl_pct']:+.2f}% ({best['pl_r']:+.2f}R) {best['exit_reason']}"
        ).strip(),
    }]


# ==============================================================================
# 7. CLI ENTRYPOINT
# ==============================================================================
def main():
    parser = argparse.ArgumentParser(description="30 SMA + RSI + Volume Trade Scanner")
    parser.add_argument("symbol", type=str, help="Symbol (e.g., RELIANCE, 'NIFTY 50')")
    parser.add_argument("--from", dest="from_date", type=str, default=None, help="Start date YYYY-MM-DD")
    parser.add_argument("--to", dest="to_date", type=str, default=None, help="End date YYYY-MM-DD")
    args = parser.parse_args()

    cn = get_rcstock_conn()
    try:
        rows = analyze_symbol(cn, args.symbol.strip().upper(), from_date=args.from_date, to_date=args.to_date)
    finally:
        cn.close()

    res = rows[0]
    print(f"\n=== {res['Symbol']} (As of {res['Bar_Date']}) ===")
    for k, v in res.items():
        if k not in ("Symbol", "Bar_Date", "Timeframe"):
            print(f"  {k:15s}: {v}")


if __name__ == "__main__":
    main()