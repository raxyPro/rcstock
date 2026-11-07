"""Candle building: ticks -> 1-minute bars, 1-minute bars -> 5 / 15 / 30 / 60-minute bars.

All times are naive IST datetimes. The NSE session is 09:15-15:30; every timeframe is aligned to 09:15,
so 60-minute bars are 09:15, 10:15 ... 14:15 and a short 15:15-15:30 bar.
"""
import threading
from datetime import datetime, time, timedelta

SESSION_START = time(9, 15)
SESSION_END = time(15, 30)
TIMEFRAMES = (1, 5, 15, 30, 60)


def minute_of(ts):
    return ts.replace(second=0, microsecond=0)


def in_session(ts):
    return SESSION_START <= ts.time() < SESSION_END


def session_open(day):
    return datetime.combine(day, SESSION_START)


def session_close(day):
    return datetime.combine(day, SESSION_END)


def bucket_of(minute, tf):
    """Start of the tf-minute bucket that contains this 1-minute bar."""
    base = session_open(minute.date())
    k = int((minute - base).total_seconds() // 60) // tf
    return base + timedelta(minutes=k * tf)


def bucket_end(bucket, tf):
    return min(bucket + timedelta(minutes=tf), session_close(bucket.date()))


def aggregate(bars):
    """bars: list of (minute, o, h, l, c, v) sorted by minute -> (o, h, l, c, v)."""
    return (bars[0][1], max(b[2] for b in bars), min(b[3] for b in bars), bars[-1][4], sum(b[5] for b in bars))


def rollup(day_bars, tf, buckets=None, now=None):
    """day_bars: {minute: (o, h, l, c, v)} for one symbol and one day.
    Returns [(bucket, o, h, l, c, v, complete)] for the given buckets (all buckets when None).
    complete = 1 when the bucket has ended (now >= bucket end), else 0 (bar still building)."""
    groups = {}
    for m in sorted(day_bars):
        b = bucket_of(m, tf)
        if buckets is None or b in buckets:
            o, h, l, c, v = day_bars[m]
            groups.setdefault(b, []).append((m, o, h, l, c, v))
    out = []
    for b, rows in sorted(groups.items()):
        done = 1 if now is None or now >= bucket_end(b, tf) else 0
        out.append((b,) + aggregate(rows) + (done,))
    return out


class MinuteBuilder:
    """Builds 1-minute bars from ticks for one feed. Thread safe (ticks arrive on the feed's thread).

    tick(sym, ts, price, cum_vol): ts = exchange time of the trade (IST); cum_vol = volume traded today
    (None for indices). Minute volume = cum_vol at the end of the minute - cum_vol at the end of the
    previous minute. For the first minute seen, the start value comes from base_fn(sym, minute) = volume
    already stored today before that minute (backfilled from history), so restarts keep volumes right.

    flush(upto) closes every open bar whose minute < upto. Finished bars are kept in self.done
    {sym: {minute: (o, h, l, c, v)}} for the whole day, so the engine can take them from whichever
    feed is active (or fill a minute another feed missed).
    """

    def __init__(self, name, base_fn=None):
        self.name = name
        self.base_fn = base_fn or (lambda sym, minute: None)
        self.lock = threading.Lock()
        self.cur = {}          # sym -> [minute, o, h, l, c, last_cum]
        self.prev_cum = {}     # sym -> cumulative volume at end of last finished minute
        self.closed_upto = {}  # sym -> last finished minute
        self.done = {}
        self.ticks = 0
        self.late = 0
        self.last_tick_at = None   # wall-clock time of the last tick received

    def tick(self, sym, ts, price, cum_vol=None, received=None):
        if price is None or price <= 0 or not in_session(ts):
            return
        m = minute_of(ts)
        with self.lock:
            self.ticks += 1
            self.last_tick_at = received
            last_closed = self.closed_upto.get(sym)
            if last_closed is not None and m <= last_closed:
                self.late += 1
                return
            bar = self.cur.get(sym)
            if bar is not None and m < bar[0]:
                self.late += 1
                return
            if bar is not None and m > bar[0]:
                self._finish(sym)
                bar = None
            if bar is None:
                if cum_vol is not None and sym not in self.prev_cum:
                    base = self.base_fn(sym, m)
                    self.prev_cum[sym] = base if base is not None else cum_vol
                self.cur[sym] = [m, price, price, price, price, cum_vol]
            else:
                bar[2] = max(bar[2], price)
                bar[3] = min(bar[3], price)
                bar[4] = price
                if cum_vol is not None:
                    bar[5] = cum_vol

    def _finish(self, sym):
        m, o, h, l, c, cum = self.cur.pop(sym)
        vol = 0
        if cum is not None:
            prev = self.prev_cum.get(sym, cum)
            vol = max(int(cum - prev), 0)
            self.prev_cum[sym] = cum
        self.done.setdefault(sym, {})[m] = (o, h, l, c, vol)
        self.closed_upto[sym] = m

    def flush(self, upto):
        """Close bars of minutes < upto (called by the engine clock a few seconds after each minute)."""
        with self.lock:
            for sym in [s for s, b in self.cur.items() if b[0] < upto]:
                self._finish(sym)

    def bars(self, sym):
        with self.lock:
            return dict(self.done.get(sym, {}))
