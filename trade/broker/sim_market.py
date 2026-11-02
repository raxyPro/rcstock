"""Offline fake market for testing the engine without Breeze. Not a pricing model."""
from __future__ import annotations

import datetime as dt
import math
import random

from .base import Broker, Contract


class SimMarket(Broker):
    def __init__(self, clock, start_spot: float = 25000.0, vol_annual: float = 0.14,
                 drift_points: float = 0.0, seed: int | None = None):
        self.clock = clock
        self.spot_px = start_spot
        self.vol = vol_annual
        self.drift = drift_points          # points per minute, to force a trending day
        self.rng = random.Random(seed)
        self._t = clock.now()

    def _advance(self):
        now = self.clock.now()
        mins = (now - self._t).total_seconds() / 60.0
        if mins > 0:
            sigma_min = self.vol / math.sqrt(252 * 375)
            self.spot_px *= math.exp(self.rng.gauss(0, sigma_min * math.sqrt(mins)))
            self.spot_px += self.drift * mins
            self._t = now

    def spot(self, underlying):
        self._advance()
        return round(self.spot_px, 2)

    def option_ltp(self, c: Contract) -> float:
        self._advance()
        expiry_close = dt.datetime.combine(c.expiry, dt.time(15, 30), tzinfo=self.clock.now().tzinfo)
        years = max((expiry_close - self.clock.now()).total_seconds(), 60) / (365 * 86400)
        s, k = self.spot_px, c.strike
        sd = s * self.vol * math.sqrt(years)
        d = (s - k) / sd if sd else 0.0
        pdf = math.exp(-0.5 * d * d) / math.sqrt(2 * math.pi)
        cdf = 0.5 * (1 + math.erf(d / math.sqrt(2)))
        call = (s - k) * cdf + sd * pdf          # Bachelier approximation
        if c.right == "others":
            return round(s, 2)
        px = call if c.right == "call" else call - (s - k)
        return round(max(px, 0.05), 2)

    def expiry_exists(self, underlying, expiry, strike=None):
        return expiry.weekday() == 1          # sim: Tuesday weekly expiries

    def future_expiry_exists(self, underlying, expiry):
        return expiry.weekday() == 1 and (expiry + dt.timedelta(days=7)).month != expiry.month

    def buy(self, c, qty, tag):
        raise NotImplementedError("wrap SimMarket in PaperBroker")

    sell = buy
