"""Special NSE trading days (Diwali Muhurat, Budget-day Saturday ...) found from Yahoo NIFTY data.

The fixed calendar (srv_config.getTradnigRange, or 'weekdays only') never includes a Sunday / holiday
session. extra_trading_days() asks Yahoo whether NIFTY (^NSEI) actually traded on each of the last
`days` days and returns the ones the calendar is missing.

A day counts as traded if EITHER
  - Yahoo has 5-minute NIFTY candles for it with real price movement, OR
  - Yahoo has a daily NIFTY candle for it whose close moved vs the previous day's close
Holiday filler rows repeat the previous close, so they don't count.
Every run prints one line with the days Yahoo says NIFTY traded, so a failed check is visible.

    from srv_tradedays import extra_trading_days
    extra = extra_trading_days(calendar_days)      # e.g. [date(2026, 11, 8)] on Muhurat Sunday
    python srv_tradedays.py                        # list the recent days NIFTY traded
"""
from datetime import date, timedelta

YAHOO_TICKER = "^NSEI"
MIN_CANDLES = 3            # 5-minute check: at least this many candles and the price must move


def _download(interval, period):
    """Yahoo NIFTY candles as a frame with a 'day' (IST date) and 'Close' column, or raise."""
    import yfinance as yf
    df = yf.download(YAHOO_TICKER, period=period, interval=interval, progress=False, auto_adjust=False)
    if df is None or df.empty:
        raise ValueError("no data returned")
    if hasattr(df.columns, "levels"):            # newer yfinance returns (field, ticker) columns
        df.columns = df.columns.get_level_values(0)
    idx = df.index
    if idx.tz is not None:
        idx = idx.tz_convert("Asia/Kolkata")
    return df.assign(day=idx.date).dropna(subset=["Close"])


def yahoo_traded_days(days=10, verbose=True):
    """Set of dates in the last `days` days on which NIFTY traded per Yahoo (5-minute OR daily data).
    Returns None if neither Yahoo source could be read (callers then just use their calendar)."""
    since = date.today() - timedelta(days=days)
    traded, notes, ok = set(), [], False

    try:                                         # 1. 5-minute candles with price movement
        df = _download("5m", f"{days + 5}d")
        ok = True
        for d, g in df.groupby("day"):
            if d >= since and len(g) >= MIN_CANDLES and g["Close"].nunique() > 1:
                traded.add(d)
    except Exception as e:
        notes.append(f"5-minute: {str(e)[:80]}")

    try:                                         # 2. daily candles whose close moved vs the previous day
        df = _download("1d", f"{days + 15}d").groupby("day")["Close"].last()
        ok = True
        moved = df[df.diff().fillna(1) != 0]
        traded |= {d for d in moved.index if d >= since}
    except Exception as e:
        notes.append(f"daily: {str(e)[:80]}")

    if verbose:
        if ok:
            print(f"  Yahoo NIFTY traded (last {days} days): "
                  + (", ".join(f"{d:%a %d-%b}" for d in sorted(traded)) or "none")
                  + (f"   [not read: {'; '.join(notes)}]" if notes else ""))
        else:
            print(f"  Yahoo trading-day check skipped - {'; '.join(notes)}")
    return traded if ok else None


def extra_trading_days(calendar_days, days=10, verbose=True):
    """Dates from the last `days` days that NIFTY traded on but `calendar_days` does not include."""
    traded = yahoo_traded_days(days, verbose)
    if not traded:
        return []
    cal = set(calendar_days)
    extra = sorted(d for d in traded if d not in cal)
    if verbose:
        print("  Special trading day(s) not in the calendar: "
              + (", ".join(f"{d:%a %d-%b-%Y}" for d in extra) or "none"))
    return extra


if __name__ == "__main__":
    yahoo_traded_days()
