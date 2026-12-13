"""getsma50200trade.py - 50/200 SMA + RSI + Volume Long-Term Cash Accumulation Scanner.

Implements SMA50_200_Rules.txt:
  1. Regime Classification (BULL / BEAR / NO_TRADE)
  2. Ranked Entry Detection (Type A: 50 SMA Pullback > Type B: 200 SMA Support > Type C: Breakout)
  3. Cash Accumulation Lifecycle Simulation (2-Week/10-Day Close Below 200 SMA Invalidation)
  4. Live Status, Current P&L (%, Points, R-Multiple), Dynamic SL, and 3R Target
  5. Optional Annotated Candlestick Chart for runprg.py PDF consolidation

Usage:
    python getsma50200trade.py RELIANCE
    python getsma50200trade.py RELIANCE --from 2026-01-01 --to 2026-12-06
    python runprg.py getsma50200trade.py --universe NIFTY50 --from 2026-01-01 --only-triggered
"""
import argparse
import os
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
SMA_FAST = 50
SMA_SLOW = 200
RSI_PERIOD = 14
VOL_AVG_PERIOD = 20

# Position Sizing & Risk Defaults
CAPITAL = 1_000_000.0         # Default ₹10,00,000
RISK_PCT = 0.01               # 1.0% risk per tranche
TARGET_R_MULTIPLE = 3.0       # Long-term 3R+ target

# Charting (for runprg.py PDF consolidation)
SAVE_CHART = True
CHART_LOOKBACK_BARS = 220
DPI = 150

# Paths (Aligned with genchart.py / runprg.py)
BASE_DIR = r"C:\Users\Hp\Dropbox\AppDev\rcstock"
MARKET_ENV = os.path.join(BASE_DIR, "market", ".env")
DATA_DIR = r"C:\Users\Hp\ramsc-od\OneDrive\Data"
CHART_OUTPUT_DIR = os.path.join(DATA_DIR, "output", "chart")


# ==============================================================================
# 2. DATABASE CONNECTION & DATA LOADING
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
# 3. INDICATORS & REGIME CLASSIFICATION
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
    out["SMA50"] = out["close"].rolling(window=SMA_FAST).mean()
    out["SMA200"] = out["close"].rolling(window=SMA_SLOW).mean()
    out["SMA200_20AGO"] = out["SMA200"].shift(20)
    out["RSI"] = compute_rsi(out["close"], length=RSI_PERIOD)
    out["VOL_AVG20"] = out["volume"].rolling(window=VOL_AVG_PERIOD).mean()
    out["VOL_RATIO"] = out["volume"] / out["VOL_AVG20"].replace(0, np.nan)

    out["HIGH_20"] = out["high"].rolling(window=20).max().shift(1)
    out["DIST_SMA50_PCT"] = (out["close"] - out["SMA50"]) / out["SMA50"] * 100.0
    out["DIST_SMA200_PCT"] = (out["close"] - out["SMA200"]) / out["SMA200"] * 100.0

    regimes = []
    for _, row in out.iterrows():
        if pd.isna(row["SMA200"]) or pd.isna(row["SMA200_20AGO"]) or pd.isna(row["RSI"]):
            regimes.append("NO_TRADE")
            continue

        if row["close"] > row["SMA200"] and row["SMA50"] > row["SMA200"] and row["SMA200"] >= row["SMA200_20AGO"]:
            regimes.append("BULL")
        elif row["close"] < row["SMA200"] and row["SMA50"] < row["SMA200"]:
            regimes.append("BEAR")
        else:
            regimes.append("NO_TRADE")

    out["REGIME"] = regimes
    return out


# ==============================================================================
# 4. ENTRY DETECTION (TYPE A > TYPE B > TYPE C) & SIMULATION
# ==============================================================================
def detect_entries(df: pd.DataFrame, start_idx: int) -> list[dict]:
    """Scans [start_idx .. len(df)-1] for long-term cash accumulation entries."""
    candidates = []

    for i in range(max(start_idx, SMA_SLOW + 20), len(df)):
        row = df.iloc[i]
        prev = df.iloc[i - 1]
        win10 = df.iloc[i - 10 : i + 1]

        if pd.isna(row["SMA200"]) or pd.isna(row["RSI"]) or pd.isna(row["VOL_RATIO"]):
            continue

        regime = row["REGIME"]
        close = float(row["close"])
        sma50 = float(row["SMA50"])
        sma200 = float(row["SMA200"])
        rsi = float(row["RSI"])
        vol_ratio = float(row["VOL_RATIO"])

        # Type A: 50 SMA Pullback (Rank 1 - 40% Tranche)
        if (
            regime == "BULL"
            and -2.0 <= row["DIST_SMA50_PCT"] <= 3.0
            and 40 <= rsi <= 55
            and prev["VOL_RATIO"] <= 0.85
            and close > float(prev["high"])
        ):
            sl = min(float(win10["low"].min()), sma200 * 0.97)
            candidates.append({
                "idx": i, "date": df.index[i], "rank": 1, "type": "Type A (50 SMA Pullback)",
                "bias": "LONG", "entry": close, "init_sl": round(sl, 2),
                "size_mult": 0.4, "rsi": round(rsi, 1), "vol_ratio": round(vol_ratio, 2)
            })
            continue

        # Type B: 200 SMA Support / Reclaim (Rank 2 - 40% Tranche)
        if (
            close > sma200
            and sma200 >= float(row["SMA200_20AGO"])
            and -2.0 <= row["DIST_SMA200_PCT"] <= 2.5
            and 35 <= rsi <= 52
            and vol_ratio >= 1.0
            and close > float(prev["high"])
        ):
            sl = min(float(win10["low"].min()), sma200 * 0.97)
            candidates.append({
                "idx": i, "date": df.index[i], "rank": 2, "type": "Type B (200 SMA Support)",
                "bias": "LONG", "entry": close, "init_sl": round(sl, 2),
                "size_mult": 0.4, "rsi": round(rsi, 1), "vol_ratio": round(vol_ratio, 2)
            })
            continue

        # Type C: Stage 2 Breakout (Rank 3 - 20% Tranche)
        if (
            not pd.isna(row["HIGH_20"])
            and close > float(row["HIGH_20"])
            and vol_ratio >= 1.5
            and 60 < rsi <= 75
            and sma50 >= sma200
        ):
            sl = min(sma50, sma200 * 0.98)
            candidates.append({
                "idx": i, "date": df.index[i], "rank": 3, "type": "Type C (Breakout)",
                "bias": "LONG", "entry": close, "init_sl": round(sl, 2),
                "size_mult": 0.2, "rsi": round(rsi, 1), "vol_ratio": round(vol_ratio, 2)
            })

    return candidates


def simulate_trade(df: pd.DataFrame, trade: dict) -> dict:
    """Simulates cash accumulation forward; invalidates on 10 consecutive closes below 200 SMA."""
    i0 = trade["idx"]
    entry = trade["entry"]
    sl = trade["init_sl"]
    risk_per_share = max(abs(entry - sl), entry * 0.03)
    target = entry + TARGET_R_MULTIPLE * risk_per_share

    status = "OPEN"
    exit_date = None
    exit_price = None
    exit_reason = ""
    below_200_streak = 0

    for j in range(i0 + 1, len(df)):
        bar = df.iloc[j]
        c = float(bar["close"])
        sma200 = float(bar["SMA200"])
        rsi = float(bar["RSI"])

        if c < sma200:
            below_200_streak += 1
        else:
            below_200_streak = 0

        # Structural Invalidation: 10 consecutive daily closes (~2 weeks) below 200 SMA with RSI < 40
        if below_200_streak >= 10 and rsi < 40:
            status = "CLOSED (INVALIDATED)"
            exit_date = df.index[j]
            exit_price = c
            exit_reason = "2-Wk Close < 200 SMA & RSI < 40"
            break

        # Trail SL up to 200 SMA * 0.97 once in profit
        if c > entry * 1.10 and sma200 * 0.97 > sl:
            sl = round(sma200 * 0.97, 2)

    last_close = float(df["close"].iloc[-1])
    ref_price = exit_price if exit_price is not None else last_close
    pl_pts = ref_price - entry
    pl_pct = (pl_pts / entry) * 100.0
    pl_r = pl_pts / risk_per_share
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
        "qty": qty,
        "exit_date": exit_date.strftime("%Y-%m-%d") if exit_date else "",
        "exit_reason": exit_reason,
    }


def pick_best_trade(simulated_trades: list[dict]) -> dict | None:
    if not simulated_trades:
        return None
    return sorted(
        simulated_trades,
        key=lambda t: (0 if t["status"] == "OPEN" else 1, t["rank"], -t["idx"]),
    )[0]


# ==============================================================================
# 5. ANNOTATED CHART GENERATOR
# ==============================================================================
def save_trade_chart(df: pd.DataFrame, symbol: str, trade: dict) -> str:
    df_plot = df.tail(CHART_LOOKBACK_BARS).copy()
    addplots = [
        mpf.make_addplot(df_plot["SMA50"], color="#1f77b4", width=1.4),
        mpf.make_addplot(df_plot["SMA200"], color="#ff7f0e", width=1.6),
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
    out_path = os.path.join(CHART_OUTPUT_DIR, f"{safe_sym}_SMA50_200_TRADE.png")

    title = (
        f"{symbol} | {trade['type']} | Entry: {trade['entry']:.2f} | "
        f"SL: {trade['curr_sl']:.2f} | Target: {trade['target']:.2f} | "
        f"P&L: {trade['pl_pct']:+.2f}% ({trade['pl_r']:+.2f}R)"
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

    if df.empty or len(df) < SMA_SLOW + 25:
        return [{
            "Symbol": meta["symbol"], "Timeframe": "D", "Bar_Date": "",
            "Triggered_Count": 0, "Pattern": "None", "Summary": "Insufficient data (<225 bars)",
        }]

    df = add_strategy_indicators(df)
    last_bar = df.iloc[-1]
    last_date_str = df.index[-1].strftime("%Y-%m-%d")

    if from_date and from_date.strip():
        mask = df.index >= pd.to_datetime(from_date.strip())
        start_idx = int(np.argmax(mask)) if mask.any() else len(df)
    else:
        start_idx = max(SMA_SLOW + 20, len(df) - 90)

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
            "Summary": f"Regime: {last_bar['REGIME']} | No A/B/C accumulation entry in range",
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
    parser = argparse.ArgumentParser(description="50/200 SMA + RSI + Volume Cash Accumulation Scanner")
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