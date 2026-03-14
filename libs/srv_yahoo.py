from datetime import date
from statistics import mode


def getYahooData(params=None):
    import json
    from datetime import datetime, timedelta, date
    import yfinance as yf
    import pandas as pd

    def _parse_date(v):
        if v is None or v == "":
            return None
        if isinstance(v, date) and not isinstance(v, datetime):
            return v
        if isinstance(v, datetime):
            return v.date()
        s = str(v).strip()
        if s == "":
            return None
        for fmt in ("%Y-%m-%d", "%d-%b-%Y", "%d-%B-%Y", "%d/%m/%Y", "%d-%m-%Y"):
            try:
                return datetime.strptime(s, fmt).date()
            except Exception:
                pass
        raise ValueError(f"Invalid date: {v} (expected YYYY-MM-DD or 01-Jan-2000)")

    if params is None:
        params = '{"symbol":"^NSEI","interval":"1d","period":"1y","calc_ind":"yes"}'

    if isinstance(params, str):
        params = json.loads(params)

    if not isinstance(params, dict):
        raise ValueError("params must be a dict/json object")

    symbol   = params.get("symbol")
    interval = params.get("interval")
    period   = params.get("period")
    calc_ind = params.get("calc_ind", "no")

    interval_norm = str(interval).strip().lower() if interval is not None else ""
    custom_by_interval = interval_norm in ("custom", "cus")
    if custom_by_interval:
        interval = (params.get("intv") or params.get("yinterval")
                    or params.get("bar_interval") or params.get("data_interval") or "1d")
        interval_norm = str(interval).strip().lower()

    if not interval_norm:
        raise ValueError("interval is required")

    period_norm = str(period).strip().lower() if period is not None else ""
    use_custom  = custom_by_interval or (period_norm in ("custom", "cus"))
    if not use_custom and not period_norm:
        raise ValueError("period is required (or use period='custom' with from_date/to_date)")

    if use_custom:
        from_date = _parse_date(params.get("from_date") or params.get("from")
                                or params.get("start") or params.get("sdt"))
        to_date   = _parse_date(params.get("to_date") or params.get("to")
                                or params.get("end") or params.get("edt"))
        if not from_date or not to_date:
            raise ValueError("from_date and to_date are required when period='custom'")
        if from_date > to_date:
            raise ValueError("from_date must be <= to_date")
        end_excl = to_date + timedelta(days=1)
        df = yf.download(
            symbol,
            start=from_date.strftime("%Y-%m-%d"),
            end=end_excl.strftime("%Y-%m-%d"),
            interval=interval,
            auto_adjust=False,
            progress=False,
        )
    else:
        df = yf.download(symbol, period=period, interval=interval,
                         auto_adjust=False, progress=False)

    if isinstance(df.columns, pd.MultiIndex):
        df.columns = [c[0] if isinstance(c, tuple) else c for c in df.columns]

    df = df.reset_index()
    dt_col = None
    if "Date" in df.columns:
        dt_col = "Date"
    elif "Datetime" in df.columns:
        dt_col = "Datetime"

    if dt_col is not None:
        df[dt_col] = pd.to_datetime(df[dt_col])
        df = df.sort_values(dt_col).reset_index(drop=True)

    # FIX 1 & 3: proper string check; FIX 2: capture returned df from calcInd
    if str(calc_ind).strip().lower() in ("yes", "y", "1", "true"):
        df = calcInd(df)

    # Standardized output columns (for DB/ETL compatibility)
    if dt_col is None:
        df["_dt"] = pd.NaT
    else:
        df["_dt"] = pd.to_datetime(df[dt_col])

    ts = datetime.now().strftime("%d-%b-%y %H:%M:%S")

    out = pd.DataFrame({
        "dt":     df["_dt"].dt.strftime("%Y-%m-%d"),
        "tm":     df["_dt"].dt.strftime("%H:%M:%S"),
        "open":   df.get("Open"),
        "high":   df.get("High"),
        "low":    df.get("Low"),
        "close":  df.get("Close"),
        "aclose": df.get("Adj Close", df.get("Close")),
        "vol":    df.get("Volume"),
        "ts":     ts,
        "source": "yahoo",
    })

    # FIX 4: copy indicator columns into output if present
    for col in ["rsi14", "ma20", "ma50", "ma100", "ma200",
                "bb_lower", "bb_mid", "bb_upper"]:
        if col in df.columns:
            out[col] = df[col].values

    out["tm"] = out["tm"].fillna("00:00:00")
    return out


def calcInd(df):
    import warnings
    with warnings.catch_warnings():
        warnings.filterwarnings(
            "ignore",
            message="pkg_resources is deprecated as an API.*",
            category=UserWarning,
            module="pandas_ta",
        )
        import pandas_ta as ta

    df["rsi14"] = ta.rsi(df["Close"], length=14)
    df["ma20"]  = df["Close"].rolling(window=20).mean()
    df["ma50"]  = df["Close"].rolling(window=50).mean()
    df["ma100"] = df["Close"].rolling(window=100).mean()
    df["ma200"] = df["Close"].rolling(window=200).mean()

    bb = ta.bbands(df["Close"], length=20, std=2)
    if bb is not None and not bb.empty:
        if any(col.startswith("BBL_") for col in bb.columns):
            for col in bb.columns:
                if col.startswith("BBL_"):
                    df["bb_lower"] = bb[col]
                elif col.startswith("BBM_"):
                    df["bb_mid"] = bb[col]
                elif col.startswith("BBU_"):
                    df["bb_upper"] = bb[col]
        elif bb.shape[1] >= 3:
            df["bb_lower"] = bb.iloc[:, 0]
            df["bb_mid"]   = bb.iloc[:, 1]
            df["bb_upper"] = bb.iloc[:, 2]

    return df  # FIX 2: must return df


if __name__ == "__main__":
    params = {
        "symbol": "^NSEI", "interval": "1d", "period": "custom",
        "from_date": "01-Jan-2025", "to_date": "13-Mar-2026", "calc_ind": "yes",
    }
    data = getYahooData(params)
    print(data.iloc[-1])