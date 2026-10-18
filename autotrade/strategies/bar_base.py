"""
Candle-based (bar) strategies.

A bar strategy looks at completed candles and says what position it wants:
+1 long, 0 flat, -1 short. The backtester (and later the live agent) turns changes in
that target into orders. The same class is meant to run in both, so keep it free of
any broker or file access.
"""
from __future__ import annotations


class BarStrategy:
    name = "bar_base"
    kind = "bar"
    DEFAULTS: dict = {}

    def __init__(self, params: dict | None = None):
        self.p = {**self.DEFAULTS, **(params or {})}

    @property
    def warmup_bars(self) -> int:
        """Bars needed before the first signal is valid."""
        return 0

    def target(self, closes: list[float], position: int) -> tuple[int, str]:
        """Called after each completed candle with all closes so far (oldest first).
        Returns (desired position, reason)."""
        raise NotImplementedError
