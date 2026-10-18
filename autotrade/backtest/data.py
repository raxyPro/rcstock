"""
Historical 1-minute candles for the backtester.

Sources
  BreezeHistory    : ICICI Breeze get_historical_data_v2, cached on disk so each
                     contract-day is downloaded once (reruns cost no API calls)
  SyntheticHistory : generated data for testing the backtester offline

A candle stamped 09:20 covers 09:20:00-09:20:59. At clock time t the backtester only
uses candles that have fully closed (start + 1 min <= t), so there is no look-ahead.
"""
from __future__ import annotations

import bisect
import csv
import datetime as dt
import logging
import math
import random
from dataclasses import dataclass
from pathlib import Path

from broker.base import BrokerError, Contract

log = logging.getLogger("bt.data")

MIN = dt.timedelta(minutes=1)


@dataclass
class Candle:
    t: dt.datetime     # naive IST start-of-minute
    o: float
    h: float
    l: float
    c: float


class Series:
    """Candles for one instrument on one day, with an as-of lookup."""

    def __init__(self, candles: list[Candle]):
        self.candles = sorted(candles, key=lambda x: x.t)
        self._ends = [x.t + MIN for x in self.candles]

    def __bool__(self):
        return bool(self.candles)

    def close_asof(self, t: dt.datetime) -> float | None:
        """Close of the last candle that has fully completed by time t."""
        i = bisect.bisect_right(self._ends, t) - 1
        return self.candles[i].c if i >= 0 else None


class DataSource:
    def spot(self, underlying: str, day: dt.date) -> Series:
        raise NotImplementedError

    def option(self, c: Contract, day: dt.date) -> Series:
        raise NotImplementedError


# ============================================================================ Breeze
class BreezeHistory(DataSource):
    def __init__(self, breeze_broker, cache_dir: str | Path):
        self.b = breeze_broker.b          # the rate-limited, error-safe SDK proxy
        self.cache = Path(cache_dir)
        self.cache.mkdir(parents=True, exist_ok=True)
        self.api_calls = 0
        self.cache_hits = 0

    # ---------------------------------------------------------------- public
    def spot(self, underlying, day):
        key = f"{underlying}_SPOT_{day:%Y%m%d}"
        return self._get(key, lambda: self._fetch(day, stock_code=underlying, exchange_code="NSE",
                                                 product_type="cash"))

    def option(self, c, day):
        key = f"{c.underlying}_{c.expiry:%Y%m%d}_{c.strike}_{c.right[0].upper()}E_{day:%Y%m%d}"
        return self._get(key, lambda: self._fetch(day, stock_code=c.underlying, exchange_code="NFO",
                                                 product_type="options",
                                                 expiry_date=f"{c.expiry.isoformat()}T07:00:00.000Z",
                                                 right=c.right, strike_price=str(c.strike)))

    # ---------------------------------------------------------------- internals
    def _get(self, key, fetch) -> Series:
        f = self.cache / f"{key}.csv"
        if f.exists():
            self.cache_hits += 1
            return Series(_read_csv(f))
        candles = fetch()
        _write_csv(f, candles)            # empty file = "no data" (holiday / no contract), also cached
        return Series(candles)

    def _fetch(self, day, **kw) -> list[Candle]:
        self.api_calls += 1
        resp = self.b.get_historical_data_v2(interval="1minute",
                                             from_date=f"{day.isoformat()}T00:00:00.000Z",
                                             to_date=f"{day.isoformat()}T23:59:59.000Z", **kw)
        if not isinstance(resp, dict):
            raise BrokerError(f"history: no response for {kw}")
        if resp.get("Status") != 200:
            err = str(resp.get("Error") or resp)
            if "limit" in err.lower():
                raise BrokerError(f"history: {err}")
            if kw.get("product_type") == "options" or "no data" in err.lower():
                log.info("no data (%s) for %s", err[:80], kw)     # e.g. probing a date that is not an expiry
                return []
            raise BrokerError(f"history: {err}")
        out = []
        for r in resp.get("Success") or []:
            t = _parse_time(r.get("datetime"))
            if t is None or t.date() != day:
                continue
            try:
                out.append(Candle(t, float(r["open"]), float(r["high"]), float(r["low"]), float(r["close"])))
            except (KeyError, TypeError, ValueError):
                continue
        return out


def _parse_time(s) -> dt.datetime | None:
    if not s:
        return None
    s = str(s).replace("T", " ").replace("Z", "")[:19]
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%d-%b-%Y %H:%M:%S"):
        try:
            return dt.datetime.strptime(s, fmt)
        except ValueError:
            pass
    return None


def _write_csv(f: Path, candles: list[Candle]):
    tmp = f.with_suffix(".tmp")
    with tmp.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["t", "o", "h", "l", "c"])
        for x in candles:
            w.writerow([x.t.strftime("%Y-%m-%d %H:%M:%S"), x.o, x.h, x.l, x.c])
    tmp.replace(f)


def _read_csv(f: Path) -> list[Candle]:
    with f.open(newline="") as fh:
        return [Candle(dt.datetime.strptime(r["t"], "%Y-%m-%d %H:%M:%S"), float(r["o"]), float(r["h"]),
                       float(r["l"]), float(r["c"])) for r in csv.DictReader(fh)]


# ============================================================================ Synthetic
class SyntheticHistory(DataSource):
    """Random-walk spot + Bachelier option prices. Only for testing the pipeline."""

    def __init__(self, seed: int = 1, start_spot: float = 25000, vol: float = 0.14,
                 expiry_weekday: int = 1, holidays: set[dt.date] | None = None):
        self.seed, self.start, self.vol = seed, start_spot, vol
        self.expiry_weekday = expiry_weekday
        self.holidays = holidays or set()
        self._spot: dict[dt.date, Series] = {}

    def _minutes(self, day):
        t = dt.datetime.combine(day, dt.time(9, 15))
        while t < dt.datetime.combine(day, dt.time(15, 30)):
            yield t
            t += MIN

    def spot(self, underlying, day):
        if day.weekday() >= 5 or day in self.holidays:
            return Series([])
        if day not in self._spot:
            rng = random.Random(self.seed * 100000 + day.toordinal())
            px = self.start * math.exp(rng.gauss(0, 0.01) * (day.toordinal() % 50) / 7)
            sig = self.vol / math.sqrt(252 * 375)
            drift = rng.choice([0, 0, 0, 1, -1]) * rng.uniform(0.5, 3)   # some trending days
            cs = []
            for t in self._minutes(day):
                o = px
                px = px * math.exp(rng.gauss(0, sig)) + drift
                cs.append(Candle(t, o, max(o, px), min(o, px), px))
            self._spot[day] = Series(cs)
        return self._spot[day]

    def option(self, c, day):
        if c.expiry.weekday() != self.expiry_weekday or c.expiry < day:
            return Series([])
        sp = self.spot(c.underlying, day)
        cs = []
        for x in sp.candles:
            exp = dt.datetime.combine(c.expiry, dt.time(15, 30))
            yrs = max((exp - x.t).total_seconds(), 60) / (365 * 86400)
            px = _bachelier(x.c, c.strike, self.vol, yrs, c.right)
            cs.append(Candle(x.t, px, px, px, px))
        return Series(cs)


def _bachelier(s, k, vol, yrs, right):
    sd = s * vol * math.sqrt(yrs)
    d = (s - k) / sd
    pdf = math.exp(-0.5 * d * d) / math.sqrt(2 * math.pi)
    cdf = 0.5 * (1 + math.erf(d / math.sqrt(2)))
    call = (s - k) * cdf + sd * pdf
    px = call if right == "call" else call - (s - k)
    return round(max(px, 0.05), 2)
