"""Broker that answers quotes and fills from historical candles at the engine's clock time."""
from __future__ import annotations

import datetime as dt
import itertools

from broker.base import Broker, BrokerError, Contract, Fill

from .data import DataSource, Series


class HistoricalBroker(Broker):
    def __init__(self, source: DataSource, clock, slippage_pct: float = 0.5):
        self.src = source
        self.clock = clock
        self.slip = slippage_pct / 100.0
        self._ids = itertools.count(1)
        self._cache: dict[tuple, Series] = {}
        self.fills: list[dict] = []

    def _t(self) -> dt.datetime:
        return self.clock.now().replace(tzinfo=None)

    def _series(self, key, loader) -> Series:
        if key not in self._cache:
            self._cache[key] = loader()
        return self._cache[key]

    def spot(self, underlying):
        day = self._t().date()
        s = self._series(("spot", underlying, day), lambda: self.src.spot(underlying, day))
        px = s.close_asof(self._t())
        if px is None:
            raise BrokerError(f"no spot data for {underlying} at {self._t():%Y-%m-%d %H:%M}")
        return px

    def option_ltp(self, c: Contract) -> float:
        day = self._t().date()
        s = self._series(("opt", c, day), lambda: self.src.option(c, day))
        px = s.close_asof(self._t())
        if px is None:
            raise BrokerError(f"no data for {c.label} at {self._t():%H:%M}")
        return px

    def expiry_exists(self, underlying, expiry, strike=None):
        """An expiry exists if its ATM call traded today."""
        if strike is None:
            try:
                spot = self.spot(underlying)
            except BrokerError:
                return False
            step = 100 if underlying in ("CNXBAN",) else 50
            strike = int(round(spot / step) * step)
        day = self._t().date()
        c = Contract(underlying, expiry, int(strike), "call")
        return bool(self._series(("opt", c, day), lambda: self.src.option(c, day)))

    def _fill(self, c, side, qty, sign):
        px = round(self.option_ltp(c) * (1 + sign * self.slip), 2)
        f = Fill(f"BT{next(self._ids)}", px, qty)
        self.fills.append({"time": self._t(), "contract": c.label, "side": side, "qty": qty, "price": px})
        return f

    def buy(self, c, qty, tag):
        return self._fill(c, "buy", qty, +1)

    def sell(self, c, qty, tag):
        return self._fill(c, "sell", qty, -1)
