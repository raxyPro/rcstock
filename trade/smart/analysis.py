"""smart - auto analysis on hourly candles (pure Python + pandas, no AI).

1. SMA50 bullish cross : hourly close crosses above the 50 SMA (previous close <= SMA, this close > SMA)
2. SMA50 slope         : straight-line fit of the hourly SMA50 over the last 10 trading days,
                         shown as % per day (of the SMA value)
3. RSI last 10 hours   : RSI(14, Wilder) values of the last 10 hourly candles - now, min, max, change, zone
"""
import pandas as pd

import config


def frame(bars):
    df = pd.DataFrame(bars)
    if df.empty:
        return df
    df["ts"] = pd.to_datetime(df["ts"])
    for c in ("opn", "hgh", "low", "cls", "vol"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["sma"] = df["cls"].rolling(config.SMA_LEN).mean()
    df["rsi"] = rsi(df["cls"], config.RSI_LEN)
    return df


def rsi(close, n):
    d = close.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    rs = up / dn
    out = 100 - 100 / (1 + rs)
    return out.where(dn != 0, 100.0)


def _r(x, n=2):
    return None if x is None or pd.isna(x) else round(float(x), n)


def analyse(bars):
    """bars: hourly candles oldest first (dicts ts opn hgh low cls vol). Returns a dict (JSON-safe)."""
    df = frame(bars)
    if df.empty:
        return {"ok": False, "msg": "no candles"}
    last = df.iloc[-1]
    out = {"ok": True, "ts": str(last["ts"]), "close": _r(last["cls"]), "bars": int(len(df))}

    # day figures
    day = df[df["ts"].dt.date == last["ts"].date()]
    prev = df[df["ts"].dt.date < last["ts"].date()]
    prev_close = prev["cls"].iloc[-1] if len(prev) else None
    out["day"] = {"date": str(last["ts"].date()), "open": _r(day["opn"].iloc[0]), "high": _r(day["hgh"].max()),
                  "low": _r(day["low"].min()), "prev_close": _r(prev_close),
                  "chg_pct": _r((last["cls"] / prev_close - 1) * 100) if prev_close else None}

    # 1. SMA50 bullish cross
    sma = {"len": config.SMA_LEN, "value": _r(last["sma"])}
    if pd.isna(last["sma"]):
        sma["msg"] = f"need {config.SMA_LEN} hourly candles"
    else:
        above = df["cls"] > df["sma"]
        cross_up = above & ~above.shift(1, fill_value=True) & df["sma"].shift(1).notna()
        idx = df.index[cross_up]
        sma["above"] = bool(above.iloc[-1])
        sma["dist_pct"] = _r((last["cls"] / last["sma"] - 1) * 100)
        sma["cross_now"] = bool(cross_up.iloc[-1])
        if len(idx):
            i = idx[-1]
            sma["last_cross_ts"] = str(df.at[i, "ts"])
            sma["bars_since_cross"] = int(len(df) - 1 - df.index.get_loc(i))
        else:
            sma["last_cross_ts"] = None
            sma["bars_since_cross"] = None
        if sma["cross_now"]:
            sma["msg"] = "Bullish cross on this candle"
        elif sma["above"] and sma["bars_since_cross"] is not None:
            sma["msg"] = f"Above SMA50 since cross {sma['bars_since_cross']} candles ago"
        else:
            sma["msg"] = "Below SMA50"
    out["sma50"] = sma

    # 2. SMA50 slope over the last 10 trading days
    slope = {"days": config.SLOPE_DAYS}
    days = sorted(df["ts"].dt.date.unique())[-config.SLOPE_DAYS:]
    seg = df[df["ts"].dt.date.isin(days) & df["sma"].notna()]
    if len(days) < config.SLOPE_DAYS or len(seg) < 5:
        slope["msg"] = f"need {config.SLOPE_DAYS} days of SMA50 values"
    else:
        x = pd.Series(range(len(seg)), dtype=float)
        y = seg["sma"].reset_index(drop=True)
        b = ((x - x.mean()) * (y - y.mean())).sum() / ((x - x.mean()) ** 2).sum()   # per candle
        per_day = b * len(seg) / len(days)
        slope["pct_per_day"] = _r(per_day / y.mean() * 100, 3)
        slope["change_pct"] = _r((y.iloc[-1] / y.iloc[0] - 1) * 100)
        slope["from"] = _r(y.iloc[0])
        slope["to"] = _r(y.iloc[-1])
        p = slope["pct_per_day"]
        slope["msg"] = "Rising" if p > 0.05 else "Falling" if p < -0.05 else "Flat"
    out["slope"] = slope

    # 3. RSI over the last 10 hours
    r = df["rsi"].dropna().tail(config.RSI_LOOKBACK)
    ri = {"len": config.RSI_LEN, "lookback": config.RSI_LOOKBACK}
    if len(r) < 2:
        ri["msg"] = "not enough candles"
    else:
        ri.update({"now": _r(r.iloc[-1], 1), "min": _r(r.min(), 1), "max": _r(r.max(), 1),
                   "change": _r(r.iloc[-1] - r.iloc[0], 1), "values": [_r(v, 1) for v in r]})
        now = ri["now"]
        zone = "overbought (>70)" if now > 70 else "oversold (<30)" if now < 30 else \
               "bullish (50-70)" if now >= 50 else "weak (30-50)"
        trend = "rising" if ri["change"] > 2 else "falling" if ri["change"] < -2 else "flat"
        crossed = []
        for lvl in (30, 50, 70):
            if r.iloc[0] < lvl <= now:
                crossed.append(f"crossed above {lvl}")
            if r.iloc[0] > lvl >= now:
                crossed.append(f"crossed below {lvl}")
        ri["zone"], ri["trend"], ri["crossed"] = zone, trend, crossed
        ri["msg"] = f"RSI {now} {zone}, {trend} over {len(r)} hours" + (f", {', '.join(crossed)}" if crossed else "")
    out["rsi"] = ri
    return out


def chart_data(bars):
    df = frame(bars)
    if df.empty:
        return {"candles": [], "sma": [], "rsi": [], "vol": []}
    # Lightweight Charts wants unix seconds; candles are IST, shown as-is (treated as UTC)
    t = ((df["ts"] - pd.Timestamp("1970-01-01")) // pd.Timedelta(seconds=1)).astype(int)
    candles = [{"time": int(a), "open": o, "high": h, "low": l, "close": c}
               for a, o, h, l, c in zip(t, df["opn"], df["hgh"], df["low"], df["cls"])]
    sma = [{"time": int(a), "value": round(v, 2)} for a, v in zip(t, df["sma"]) if not pd.isna(v)]
    rs = [{"time": int(a), "value": round(v, 1)} for a, v in zip(t, df["rsi"]) if not pd.isna(v)]
    vol = [{"time": int(a), "value": float(v) if not pd.isna(v) else 0,
            "color": "rgba(22,163,74,.45)" if c >= o else "rgba(220,38,38,.45)"}
           for a, v, o, c in zip(t, df["vol"], df["opn"], df["cls"])]
    return {"candles": candles, "sma": sma, "rsi": rs, "vol": vol}


def to_unix(ts):
    return int(pd.Timestamp(ts).value // 10**9)


def cross_status(bars, ignore=("15:15",)):
    """Last 50 SMA cross on hourly closes (ignored candle times left out, like TradingView).
    Returns dir 'BULL' / 'BEAR' / None, bars since the cross, its time, close, day change %, close vs SMA %."""
    bars = [b for b in bars if f"{b['ts']:%H:%M}" not in ignore]
    df = frame(bars)
    if df.empty:
        return None
    last = df.iloc[-1]
    out = {"close": _r(last["cls"]), "ts": last["ts"], "sma": _r(last["sma"]), "dir": None}
    prev = df[df["ts"].dt.date < last["ts"].date()]
    if len(prev):
        out["chg_pct"] = _r((last["cls"] / prev["cls"].iloc[-1] - 1) * 100)
    if pd.isna(last["sma"]):
        return out
    out["dist_pct"] = _r((last["cls"] / last["sma"] - 1) * 100)
    ok = df["sma"].notna() & df["sma"].shift(1).notna()
    up = ok & (df["cls"].shift(1) <= df["sma"].shift(1)) & (df["cls"] > df["sma"])
    dn = ok & (df["cls"].shift(1) >= df["sma"].shift(1)) & (df["cls"] < df["sma"])
    idx = df.index[up | dn]
    if len(idx):
        k = idx[-1]
        out["dir"] = "BULL" if up.loc[k] else "BEAR"
        out["since"] = int(len(df) - 1 - df.index.get_loc(k))
        out["cross_ts"] = df.at[k, "ts"]
    else:
        out["dir"] = "BULL" if last["cls"] > last["sma"] else "BEAR"
        out["since"] = None
    return out
