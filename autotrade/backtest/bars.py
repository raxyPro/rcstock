"""
OHLC candles for bar-based backtests: 15m, 60m and daily Nifty.

Breeze serves 1minute / 5minute / 30minute / 1day history. Intraday timeframes are built
from 5-minute candles, grouped on NSE session boundaries starting 09:15
(15m: 09:15, 09:30 ...; 60m: 09:15, 10:15 ... 15:15). Daily uses Breeze's 1day candles.

Downloads are cached on disk in fixed date chunks, so reruns cost no API calls.
"""
from __future__ import annotations

import csv
import datetime as dt
import logging
import math
import random
from dataclasses import dataclass
from pathlib import Path

from broker.base import BrokerError

log = logging.getLogger("bt.bars")

TIMEFRAMES = {"5m": 5, "15m": 15, "30m": 30, "60m": 60, "1d": None}
SESSION_OPEN = dt.time(9, 15)
SESSION_CLOSE = dt.time(15, 30)


@dataclass
class Bar:
    t: dt.datetime        # bar start (IST, naive)
    o: float
    h: float
    l: float
    c: float
    v: float = 0.0


def norm_tf(tf: str) -> str:
    t = str(tf).lower().replace("min", "m").replace("minute", "m").replace("hour", "60m").replace("day", "1d")
    t = {"1h": "60m", "60": "60m", "15": "15m", "d": "1d", "daily": "1d", "1day": "1d"}.get(t, t)
    if t not in TIMEFRAMES:
        raise ValueError(f"timeframe '{tf}' not supported - use one of {', '.join(TIMEFRAMES)}")
    return t


# ============================================================================ resampling
def resample(bars: list[Bar], tf: str) -> list[Bar]:
    tf = norm_tf(tf)
    if not bars:
        return []
    if tf == "1d":
        out: dict[dt.date, Bar] = {}
        for b in sorted(bars, key=lambda x: x.t):
            d = b.t.date()
            if d not in out:
                out[d] = Bar(dt.datetime.combine(d, dt.time(0, 0)), b.o, b.h, b.l, b.c, b.v)
            else:
                x = out[d]
                x.h, x.l, x.c, x.v = max(x.h, b.h), min(x.l, b.l), b.c, x.v + b.v
        return list(out.values())
    mins = TIMEFRAMES[tf]
    out_l: list[Bar] = []
    cur_key = None
    for b in sorted(bars, key=lambda x: x.t):
        if not (SESSION_OPEN <= b.t.time() < SESSION_CLOSE):
            continue
        since = (b.t.hour * 60 + b.t.minute) - (SESSION_OPEN.hour * 60 + SESSION_OPEN.minute)
        start = dt.datetime.combine(b.t.date(), SESSION_OPEN) + dt.timedelta(minutes=(since // mins) * mins)
        if start != cur_key:
            out_l.append(Bar(start, b.o, b.h, b.l, b.c, b.v))
            cur_key = start
        else:
            x = out_l[-1]
            x.h, x.l, x.c, x.v = max(x.h, b.h), min(x.l, b.l), b.c, x.v + b.v
    return out_l


# ============================================================================ sources
class BarSource:
    def bars(self, symbol: str, tf: str, start: dt.date, end: dt.date) -> list[Bar]:
        raise NotImplementedError


class CsvBars(BarSource):
    """Your own data: CSV with columns datetime/date, open, high, low, close [, volume].
    Any finer timeframe is resampled to the one requested."""

    def __init__(self, path: str | Path):
        self.path = Path(path)

    def bars(self, symbol, tf, start, end):
        rows = []
        with self.path.open(newline="", encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                r = {k.strip().lower(): v for k, v in r.items() if k}
                t = _parse_time(r.get("datetime") or r.get("date") or r.get("time") or r.get("timestamp"))
                if t is None:
                    continue
                try:
                    rows.append(Bar(t, float(r["open"]), float(r["high"]), float(r["low"]), float(r["close"]),
                                    float(r.get("volume") or 0)))
                except (KeyError, ValueError):
                    continue
        rows = [b for b in rows if start <= b.t.date() <= end]
        if norm_tf(tf) == "1d" and all(b.t.time() == dt.time(0, 0) for b in rows[:5]):
            return sorted(rows, key=lambda b: b.t)
        return resample(rows, tf)


class BreezeBars(BarSource):
    """Nifty index candles from Breeze get_historical_data_v2, cached per date chunk."""

    CHUNK_DAYS = {"5minute": 10, "1day": 365}      # keeps each call under Breeze's row limit

    def __init__(self, breeze_broker, cache_dir: str | Path):
        self.b = breeze_broker.b
        self.cache = Path(cache_dir)
        self.cache.mkdir(parents=True, exist_ok=True)
        self.api_calls = 0
        self.cache_hits = 0

    _sym = "NIFTY"

    def bars(self, symbol, tf, start, end):
        tf = norm_tf(tf)
        self._sym = symbol
        interval = "1day" if tf == "1d" else "5minute"
        raw = []
        for c0, c1 in self._chunks(interval, start, end):
            raw += self._chunk(symbol, interval, c0, c1)
        raw = [b for b in raw if start <= b.t.date() <= end]
        if tf == "1d":
            return sorted({b.t.date(): b for b in raw}.values(), key=lambda b: b.t)
        return resample(raw, tf)

    def calls_needed(self, tf, start, end, symbol="NIFTY") -> int:
        self._sym = symbol
        interval = "1day" if norm_tf(tf) == "1d" else "5minute"
        return sum(1 for c0, c1 in self._chunks(interval, start, end)
                   if not self._file(interval, c0, c1).exists())

    def _chunks(self, interval, start, end):
        n = self.CHUNK_DAYS[interval]
        anchor = dt.date(2000, 1, 1)
        c0 = anchor + dt.timedelta(days=((start - anchor).days // n) * n)   # fixed grid -> stable cache keys
        while c0 <= end:
            c1 = c0 + dt.timedelta(days=n - 1)
            yield c0, c1
            c0 = c1 + dt.timedelta(days=1)

    def _file(self, interval, c0, c1):
        return self.cache / f"{self._sym}_{interval}_{c0:%Y%m%d}_{c1:%Y%m%d}.csv"

    def _chunk(self, symbol, interval, c0, c1) -> list[Bar]:
        f = self._file(interval, c0, c1)
        if f.exists():
            self.cache_hits += 1
            return _read(f)
        self.api_calls += 1
        resp = self.b.get_historical_data_v2(interval=interval, from_date=f"{c0.isoformat()}T00:00:00.000Z",
                                             to_date=f"{c1.isoformat()}T23:59:59.000Z", stock_code=symbol,
                                             exchange_code="NSE", product_type="cash")
        if not isinstance(resp, dict):
            raise BrokerError("history: no response")
        if resp.get("Status") != 200:
            err = str(resp.get("Error") or resp)
            if "no data" not in err.lower():
                raise BrokerError(f"history {interval} {c0}..{c1}: {err}")
        bars = []
        for r in resp.get("Success") or []:
            t = _parse_time(r.get("datetime"))
            if t is None:
                continue
            if interval == "1day":
                t = dt.datetime.combine(t.date(), dt.time(0, 0))
            try:
                bars.append(Bar(t, float(r["open"]), float(r["high"]), float(r["low"]), float(r["close"]),
                                float(r.get("volume") or 0)))
            except (KeyError, TypeError, ValueError):
                continue
        if c1 < dt.date.today():          # never cache a chunk that can still grow
            _write(f, bars)
        return bars


class SyntheticBars(BarSource):
    """Random trending walk, for testing the pipeline only."""

    def __init__(self, seed=1, start_px=22000.0):
        self.seed, self.start_px = seed, start_px

    def bars(self, symbol, tf, start, end):
        rng = random.Random(self.seed)
        px, regime, out = self.start_px, 0.0, []
        d = dt.date(2023, 1, 2)                       # fixed anchor: same series for every timeframe
        while d <= end:
            if d.weekday() < 5:
                if rng.random() < 0.05:
                    regime = rng.choice([-1, 0, 1]) * rng.uniform(0.2, 0.8)
                t = dt.datetime.combine(d, SESSION_OPEN)
                while t.time() < SESSION_CLOSE:
                    o = px
                    px *= math.exp(rng.gauss(regime * 0.00004, 0.0011))
                    out.append(Bar(t, o, max(o, px) * 1.0003, min(o, px) * 0.9997, px))
                    t += dt.timedelta(minutes=5)
            d += dt.timedelta(days=1)
        out = [b for b in out if start <= b.t.date() <= end]
        return resample(out, tf)


# ============================================================================ helpers
def _parse_time(s):
    if not s:
        return None
    s = str(s).strip().replace("T", " ").replace("Z", "")
    fmts = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d", "%d-%m-%Y %H:%M:%S", "%d-%m-%Y %H:%M",
            "%d-%m-%Y", "%d-%b-%Y %H:%M:%S", "%d-%b-%Y", "%d/%m/%Y %H:%M", "%d/%m/%Y")
    for cand in (s, s[:19], s[:16], s[:11].strip(), s[:10]):
        for fmt in fmts:
            try:
                return dt.datetime.strptime(cand, fmt)
            except ValueError:
                pass
    return None


def _write(f: Path, bars):
    tmp = f.with_suffix(".tmp")
    with tmp.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["t", "o", "h", "l", "c", "v"])
        for b in bars:
            w.writerow([b.t.strftime("%Y-%m-%d %H:%M:%S"), b.o, b.h, b.l, b.c, b.v])
    tmp.replace(f)


def _read(f: Path):
    with f.open(newline="") as fh:
        return [Bar(dt.datetime.strptime(r["t"], "%Y-%m-%d %H:%M:%S"), float(r["o"]), float(r["h"]),
                    float(r["l"]), float(r["c"]), float(r["v"])) for r in csv.DictReader(fh)]
