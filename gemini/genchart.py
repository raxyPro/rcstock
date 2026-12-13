"""genchart.py - Technical Candlestick Chart Generator (Daily / Weekly / Monthly).

Reads OHLCV data from rcstock (market/.env) and saves a high-resolution PNG chart
with optional SMAs, Bollinger Bands, Volume, and RSI to output\\chart.
Compatible with runprg.py batch runner.

Usage:
    python genchart.py RELIANCE
    python genchart.py "NIFTY 50"
"""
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
# 1. USER CONFIGURATION PARAMETERS (EDIT THESE AS NEEDED)
# ==============================================================================
PERIOD = "D"                  # "D" = Daily (default), "W" = Weekly, "M" = Monthly
FROM_DATE = "2022-01-01"      # Start date "YYYY-MM-DD" | "" (blank) = full available data
TO_DATE = ""                  # End date "YYYY-MM-DD"   | "" (blank) = up to latest date

# Moving Averages (Set to 0 to hide that SMA)
SMA_1 = 50                    # First SMA period (e.g., 20; 0 = disabled)
SMA_2 = 0                     # Second SMA period (e.g., 50; 0 = disabled)

# Bollinger Bands
SHOW_BB = False               # True = display Bollinger Bands, False = hide
BB_PERIOD = 20                # Bollinger Band moving average length
BB_STD = 2.0                  # Standard deviation multiplier

# RSI (Relative Strength Index)
SHOW_RSI = True               # True = display RSI subplot, False = hide
RSI_PERIOD = 14               # RSI lookback period
RSI_OVERBOUGHT = 70           # Upper reference line
RSI_OVERSOLD = 30             # Lower reference line

# Display & Volume
SHOW_VOLUME = True            # True = display volume bars, False = hide
CHART_STYLE = "yahoo"         # mplfinance style: "yahoo", "charles", "nightclouds", "classic"
FIG_RATIO = (16, 9)           # Base width-to-height aspect ratio
FIG_SCALE = 1.25              # Base overall chart scaling / font size
DPI = 150                     # Saved image resolution

# Dynamic Sizing for Daily ("D") Charts Based on Number of Years Plotted
AUTO_SCALE_DAILY_BY_YEARS = True
DAILY_WIDTH_PER_YEAR = 3.2    # Added width ratio per year beyond year 1
MIN_DAILY_WIDTH_RATIO = 16.0  # Minimum width ratio for <= 1 year
MAX_DAILY_WIDTH_RATIO = 48.0  # Cap width ratio for very long histories

# Paths (Aligned with runprg.py / dailypat.py)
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
    """Fetches full history up to `to_date` so indicators have complete warmup."""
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
# 3. RESAMPLING & TECHNICAL INDICATORS
# ==============================================================================
def resample_ohlcv(df: pd.DataFrame, period: str) -> pd.DataFrame:
    p = period.strip().upper()
    if p == "D":
        return df.copy()
    if p == "W":
        rule = "W-FRI"
    elif p == "M":
        rule = "ME"
    else:
        raise ValueError(f"Invalid PERIOD '{period}'. Must be 'D', 'W', or 'M'.")

    agg_dict = {
        "open": "first",
        "high": "max",
        "low": "min",
        "close": "last",
        "volume": "sum",
    }
    return df.resample(rule).agg(agg_dict).dropna(subset=["open", "high", "low", "close"])


def compute_rsi(series: pd.Series, length: int = 14) -> pd.Series:
    """Wilder's smoothed RSI."""
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / length, min_periods=length, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / length, min_periods=length, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return 100.0 - (100.0 / (1.0 + rs))


def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()

    if SMA_1 and SMA_1 > 0:
        out[f"SMA_{SMA_1}"] = out["close"].rolling(window=int(SMA_1)).mean()

    if SMA_2 and SMA_2 > 0:
        out[f"SMA_{SMA_2}"] = out["close"].rolling(window=int(SMA_2)).mean()

    if SHOW_BB:
        bb_mid = out["close"].rolling(window=int(BB_PERIOD)).mean()
        bb_std = out["close"].rolling(window=int(BB_PERIOD)).std()
        out["BB_MID"] = bb_mid
        out["BB_UPPER"] = bb_mid + (BB_STD * bb_std)
        out["BB_LOWER"] = bb_mid - (BB_STD * bb_std)

    if SHOW_RSI:
        out["RSI"] = compute_rsi(out["close"], length=int(RSI_PERIOD))

    return out


# ==============================================================================
# 4. CHART BUILDER & SAVER
# ==============================================================================
def get_daily_fig_params(df: pd.DataFrame) -> tuple[tuple[float, float], float]:
    """Computes (figratio, figscale) for daily charts based on years spanned."""
    base_w, base_h = float(FIG_RATIO[0]), float(FIG_RATIO[1])
    base_scale = float(FIG_SCALE)

    if not AUTO_SCALE_DAILY_BY_YEARS or len(df) < 2:
        return (base_w, base_h), base_scale

    span_days = max((df.index[-1] - df.index[0]).days, 1)
    years_asked = span_days / 365.25

    extra_years = max(0.0, years_asked - 1.0)
    target_w = min(
        float(MAX_DAILY_WIDTH_RATIO),
        max(float(MIN_DAILY_WIDTH_RATIO), base_w + extra_years * float(DAILY_WIDTH_PER_YEAR)),
    )

    # Gently scale up overall size/text for longer spans while keeping a safe ceiling
    scale_boost = 1.0 + min(0.35, 0.04 * extra_years)
    eff_scale = min(1.75, round(base_scale * scale_boost, 3))
    return (round(target_w, 2), base_h), eff_scale


def build_and_save_chart(df: pd.DataFrame, symbol: str, period: str, from_dt: str, to_dt: str) -> str:
    addplots = []
    legend_labels = []

    if SMA_1 and SMA_1 > 0 and f"SMA_{SMA_1}" in df.columns and df[f"SMA_{SMA_1}"].notna().any():
        addplots.append(mpf.make_addplot(df[f"SMA_{SMA_1}"], color="#1f77b4", width=1.4))
        legend_labels.append(f"SMA {SMA_1}")

    if SMA_2 and SMA_2 > 0 and f"SMA_{SMA_2}" in df.columns and df[f"SMA_{SMA_2}"].notna().any():
        addplots.append(mpf.make_addplot(df[f"SMA_{SMA_2}"], color="#ff7f0e", width=1.4))
        legend_labels.append(f"SMA {SMA_2}")

    if SHOW_BB and "BB_UPPER" in df.columns and df["BB_UPPER"].notna().any():
        addplots.append(mpf.make_addplot(df["BB_UPPER"], color="#7f7f7f", linestyle="--", width=1.0))
        addplots.append(mpf.make_addplot(df["BB_MID"], color="#9467bd", linestyle=":", width=0.9))
        addplots.append(mpf.make_addplot(df["BB_LOWER"], color="#7f7f7f", linestyle="--", width=1.0))
        legend_labels.append(f"BB({BB_PERIOD}, {BB_STD})")

    has_vol = bool(SHOW_VOLUME and (df["volume"].sum() > 0))
    rsi_panel = 2 if has_vol else 1

    if SHOW_RSI and "RSI" in df.columns and df["RSI"].notna().any():
        addplots.append(
            mpf.make_addplot(
                df["RSI"],
                panel=rsi_panel,
                color="#2ca02c",
                width=1.2,
                ylabel=f"RSI({RSI_PERIOD})",
                ylim=(0, 100),
            )
        )
        addplots.append(mpf.make_addplot(pd.Series(RSI_OVERBOUGHT, index=df.index), panel=rsi_panel, color="#d62728", linestyle="--", width=0.8))
        addplots.append(mpf.make_addplot(pd.Series(RSI_OVERSOLD, index=df.index), panel=rsi_panel, color="#17becf", linestyle="--", width=0.8))

    if has_vol and SHOW_RSI:
        panel_ratios = (6, 2, 2)
    elif has_vol or SHOW_RSI:
        panel_ratios = (6, 2)
    else:
        panel_ratios = (1,)

    if period.strip().upper() == "D":
        fig_ratio, fig_scale = get_daily_fig_params(df)
    else:
        fig_ratio, fig_scale = FIG_RATIO, FIG_SCALE

    period_names = {"D": "Daily", "W": "Weekly", "M": "Monthly"}
    tf_label = period_names.get(period.upper(), period.upper())
    start_str = df.index[0].strftime("%Y-%m-%d")
    end_str = df.index[-1].strftime("%Y-%m-%d")

    ind_summary = " | ".join(legend_labels) if legend_labels else "Price Action"
    title = f"{symbol} ({tf_label})  [{start_str} to {end_str}]  |  {ind_summary}"

    os.makedirs(CHART_OUTPUT_DIR, exist_ok=True)
    safe_sym = symbol.replace(" ", "_").replace("&", "AND").replace("/", "_")
    from_tag = from_dt.strip() if (from_dt and from_dt.strip()) else "FULL"
    to_tag = to_dt.strip() if (to_dt and to_dt.strip()) else end_str
    filename = f"{safe_sym}_{period.upper()}_{from_tag}_to_{to_tag}.png"
    out_path = os.path.join(CHART_OUTPUT_DIR, filename)

    plot_kwargs = dict(
        type="candle",
        style=CHART_STYLE,
        title=title,
        ylabel="Price",
        volume=has_vol,
        panel_ratios=panel_ratios,
        figratio=fig_ratio,
        figscale=fig_scale,
        datetime_format="%d-%b-%y",
        xrotation=20,
        warn_too_much_data=10000,
        savefig=dict(fname=out_path, dpi=DPI, bbox_inches="tight"),
    )
    if addplots:
        plot_kwargs["addplot"] = addplots

    mpf.plot(df, **plot_kwargs)
    return out_path


# ==============================================================================
# 5. PUBLIC CALLABLE INTERFACE (FOR runprg.py BATCH RUNNER)
# ==============================================================================
def analyze_symbol(
    cn,
    symbol: str,
    as_of_date: str | None = None,
    from_date: str | None = None,
    to_date: str | None = None,
    period: str | None = None,
) -> list[dict]:
    """Generates and saves chart for `symbol`, returning metadata row for runprg.py."""
    eff_period = (period or PERIOD).strip().upper()
    if eff_period not in ("D", "W", "M"):
        raise ValueError(f"Invalid period '{eff_period}'. Must be 'D', 'W', or 'M'.")

    eff_from = from_date if from_date is not None else FROM_DATE
    eff_to = to_date or as_of_date or TO_DATE

    meta = get_security_meta(cn, symbol)
    sid = int(meta["security_id"])
    df_daily = fetch_daily_ohlcv(cn, sid, eff_to)

    if df_daily.empty:
        return [{
            "Symbol": meta["symbol"],
            "Timeframe": eff_period,
            "Bar_Date": "",
            "Close": np.nan,
            "Chart_File": "",
            "Triggered_Count": 0,
            "Summary": f"No price data up to '{eff_to or 'latest'}'",
        }]

    df_tf = resample_ohlcv(df_daily, eff_period)
    df_tf = add_indicators(df_tf)

    if eff_from and eff_from.strip():
        df_plot = df_tf.loc[df_tf.index >= pd.to_datetime(eff_from.strip())].copy()
    else:
        df_plot = df_tf.copy()

    if df_plot.empty:
        return [{
            "Symbol": meta["symbol"],
            "Timeframe": eff_period,
            "Bar_Date": "",
            "Close": np.nan,
            "Chart_File": "",
            "Triggered_Count": 0,
            "Summary": f"No bars after FROM_DATE='{eff_from}'",
        }]

    saved_file = build_and_save_chart(df_plot, meta["symbol"], eff_period, eff_from, eff_to)
    last_bar = df_plot.iloc[-1]
    end_str = df_plot.index[-1].strftime("%Y-%m-%d")

    return [{
        "Symbol": meta["symbol"],
        "Timeframe": eff_period,
        "Bar_Date": end_str,
        "Close": round(float(last_bar["close"]), 2),
        "Chart_File": saved_file,
        "Triggered_Count": 1,
        "Summary": f"Saved {eff_period} chart -> {os.path.basename(saved_file)}",
    }]


# ==============================================================================
# 6. CLI ENTRYPOINT (SYMBOL REQUIRED)
# ==============================================================================
def main():
    if len(sys.argv) < 2 or not sys.argv[1].strip():
        print("Error: Symbol is required. Program will not run with a blank symbol.")
        print("Usage: python genchart.py <SYMBOL>")
        sys.exit(1)

    symbol = sys.argv[1].strip().upper()
    cn = get_rcstock_conn()
    try:
        rows = analyze_symbol(cn, symbol)
    finally:
        cn.close()

    res = rows[0]
    if not res["Chart_File"]:
        print(f"Error: {res['Summary']}")
        sys.exit(1)

    print(f"Chart generated and saved to: {res['Chart_File']}")


if __name__ == "__main__":
    main()