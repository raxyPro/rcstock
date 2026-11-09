"""Special NSE trading days (Diwali Muhurat, Budget-day Saturday ...) found from Yahoo NIFTY data.

The fixed calendar (srv_config.getTradnigRange, or 'weekdays only') never includes a Sunday / holiday
session. extra_trading_days() asks Yahoo whether NIFTY (^NSEI) actually traded on each of the last
`days` days and returns the ones the calendar is missing.

A day counts as traded only if Yahoo has 5-minute NIFTY candles for it with real price movement,
because Yahoo's daily data sometimes has filler rows on holidays.

    from srv_tradedays import extra_trading_days
    extra = extra_trading_days(calendar_days)      # e.g. [date(2026, 11, 8)] on Muhurat Sunday
"""
from datetime import date, timedelta

YAHOO_TICKER = "^NSEI"
MIN_CANDLES = 3            # a day needs at least this many 5-minute candles ...
                           # ... and the price must actually move (not one repeated value)


def yahoo_traded_days(days=10):
    """Set of dates in the last `days` days on which NIFTY traded, per Yahoo 5-minute candles.
    Returns None if Yahoo can't be reached (callers then just use their calendar)."""
    try:
        import yfinance as yf
        df = yf.download(YAHOO_TICKER, period=f"{days + 5}d", interval="5m",
                         progress=False, auto_adjust=False)
    except Exception as e:                       # no yfinance / no internet
        print(f"  Yahoo trading-day check skipped: {e}")
        return None
    if df is None or df.empty:
        print("  Yahoo trading-day check skipped: no NIFTY data returned")
        return None
    if hasattr(df.columns, "levels"):            # newer yfinance returns (field, ticker) columns
        df.columns = df.columns.get_level_values(0)
    idx = df.index
    idx = idx.tz_convert("Asia/Kolkata") if idx.tz is not None else idx
    df = df.assign(day=idx.date)
    since = date.today() - timedelta(days=days)
    traded = set()
    for d, g in df.groupby("day"):
        if d >= since and len(g) >= MIN_CANDLES and g["Close"].nunique() > 1:
            traded.add(d)
    return traded


def extra_trading_days(calendar_days, days=10, verbose=True):
    """Dates from the last `days` days that NIFTY traded on but `calendar_days` does not include."""
    traded = yahoo_traded_days(days)
    if not traded:
        return []
    cal = set(calendar_days)
    extra = sorted(d for d in traded if d not in cal)
    if verbose and extra:
        print("  Special trading day(s) found on Yahoo NIFTY: "
              + ", ".join(f"{d:%a %d-%b-%Y}" for d in extra))
    return extra


if __name__ == "__main__":
    t = yahoo_traded_days()
    print("NIFTY traded on (last 10 days):", ", ".join(f"{d:%a %d-%b}" for d in sorted(t or [])) or "-")
