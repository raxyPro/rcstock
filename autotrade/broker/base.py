from __future__ import annotations

import datetime as dt
from abc import ABC, abstractmethod
from dataclasses import dataclass


class BrokerError(Exception):
    """API call failed (network, auth, bad response)."""


class RateLimitError(BrokerError):
    """Broker refused the call because the API call limit was hit."""


class OrderError(BrokerError):
    """An order was rejected, cancelled or not filled in time."""


@dataclass(frozen=True)
class Contract:
    underlying: str
    expiry: dt.date
    strike: int
    right: str  # "call" | "put"

    @property
    def label(self) -> str:
        if self.right == "others":
            return f"{self.underlying} {self.expiry:%d%b} FUT"
        return f"{self.underlying} {self.expiry:%d%b} {self.strike} {'CE' if self.right == 'call' else 'PE'}"

    @property
    def is_future(self) -> bool:
        return self.right == "others"

    @staticmethod
    def future(underlying: str, expiry: dt.date) -> "Contract":
        return Contract(underlying, expiry, 0, "others")


@dataclass
class Fill:
    order_id: str
    price: float
    qty: int


class Broker(ABC):
    @abstractmethod
    def spot(self, underlying: str) -> float: ...

    @abstractmethod
    def option_ltp(self, c: Contract) -> float: ...

    @abstractmethod
    def expiry_exists(self, underlying: str, expiry: dt.date, strike: int | None = None) -> bool: ...

    def future_expiry_exists(self, underlying: str, expiry: dt.date) -> bool:
        return False

    @abstractmethod
    def buy(self, c: Contract, qty: int, tag: str) -> Fill: ...

    @abstractmethod
    def sell(self, c: Contract, qty: int, tag: str) -> Fill: ...

    def positions(self) -> list:
        return []
