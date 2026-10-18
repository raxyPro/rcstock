"""Paper broker: quotes come from a real (or simulated) source, fills are simulated."""
from __future__ import annotations

import itertools
import logging

from .base import Broker, Contract, Fill

log = logging.getLogger("paper")


class PaperBroker(Broker):
    def __init__(self, quotes: Broker, slippage_pct: float = 0.5):
        self.q = quotes
        self.slip = slippage_pct / 100.0
        self._ids = itertools.count(1)

    def spot(self, underlying):
        return self.q.spot(underlying)

    def option_ltp(self, c):
        return self.q.option_ltp(c)

    def expiry_exists(self, underlying, expiry, strike=None):
        return self.q.expiry_exists(underlying, expiry, strike)

    def future_expiry_exists(self, underlying, expiry):
        return self.q.future_expiry_exists(underlying, expiry)

    def buy(self, c: Contract, qty: int, tag: str) -> Fill:
        px = round(self.q.option_ltp(c) * (1 + self.slip), 2)
        log.info("[PAPER] BUY  %s x%d @ %.2f", c.label, qty, px)
        return Fill(f"P{next(self._ids)}", px, qty)

    def sell(self, c: Contract, qty: int, tag: str) -> Fill:
        px = round(self.q.option_ltp(c) * (1 - self.slip), 2)
        log.info("[PAPER] SELL %s x%d @ %.2f", c.label, qty, px)
        return Fill(f"P{next(self._ids)}", px, qty)
