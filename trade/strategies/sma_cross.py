"""
Moving-average crossover on Nifty.

  Bullish cross (fast crosses above slow)  -> buy  QTY
  Bearish cross (fast crosses below slow)  -> sell (exit; or go short if ALLOW_SHORT)
"""
from __future__ import annotations

from .bar_base import BarStrategy


def sma(values: list[float], n: int, end: int) -> float | None:
    """Simple moving average of values[end-n+1 .. end]."""
    if end + 1 < n:
        return None
    return sum(values[end - n + 1:end + 1]) / n


def ema_series(values: list[float], n: int) -> list[float | None]:
    out: list[float | None] = [None] * len(values)
    if len(values) < n:
        return out
    k = 2 / (n + 1)
    e = sum(values[:n]) / n
    out[n - 1] = e
    for i in range(n, len(values)):
        e = values[i] * k + e * (1 - k)
        out[i] = e
    return out


class SmaCross(BarStrategy):
    name = "sma_cross"
    DEFAULTS = {
        "FAST": 20,
        "SLOW": 50,
        "MA_TYPE": "sma",         # "sma" or "ema"
        "ALLOW_SHORT": False,     # False = long-only (flat after a bearish cross)
        "ENTER_ON_START": False,  # True = take the current trend at the start date instead of waiting for a cross
    }

    @property
    def warmup_bars(self) -> int:
        return int(self.p["SLOW"]) + 1

    def _ema_update(self, closes):
        """Incremental EMAs: the engine passes a growing list, so only new closes are processed."""
        if not hasattr(self, "_ema"):
            self._ema = {"seen": 0, "f": [], "s": []}
        st = self._ema
        if len(closes) < st["seen"]:              # history restarted
            st.update(seen=0, f=[], s=[])
        for i in range(st["seen"], len(closes)):
            for key, n in (("f", int(self.p["FAST"])), ("s", int(self.p["SLOW"]))):
                arr = st[key]
                if i + 1 < n:
                    arr.append(None)
                elif i + 1 == n:
                    arr.append(sum(closes[:n]) / n)
                else:
                    k = 2 / (n + 1)
                    arr.append(closes[i] * k + arr[-1] * (1 - k))
        st["seen"] = len(closes)
        return st["f"], st["s"]

    def _mas(self, closes):
        f, s = int(self.p["FAST"]), int(self.p["SLOW"])
        i = len(closes) - 1
        if i < 1:
            return None, None, None, None
        if self.p["MA_TYPE"] == "ema":
            fe, se = self._ema_update(closes)
            return fe[i - 1], se[i - 1], fe[i], se[i]
        return sma(closes, f, i - 1), sma(closes, s, i - 1), sma(closes, f, i), sma(closes, s, i)

    def target(self, closes, position):
        pf, ps, cf, cs = self._mas(closes)
        if None in (pf, ps, cf, cs):
            return position, ""
        bull = pf <= ps and cf > cs
        bear = pf >= ps and cf < cs
        short_ok = bool(self.p["ALLOW_SHORT"])
        price_mode = int(self.p["FAST"]) == 1
        ma = f"{str(self.p['MA_TYPE']).upper()} {self.p['SLOW']}"
        if bull:
            return 1, (f"price crossed above {ma}" if price_mode else f"bullish cross {self.p['FAST']}/{self.p['SLOW']}")
        if bear:
            return (-1 if short_ok else 0), (f"price crossed below {ma}" if price_mode
                                             else f"bearish cross {self.p['FAST']}/{self.p['SLOW']}")
        return position, ""

    def initial_target(self, closes) -> tuple[int, str]:
        """Used once at the start date when ENTER_ON_START is True."""
        _, _, cf, cs = self._mas(closes)
        if cf is None or cs is None:
            return 0, ""
        if cf > cs:
            return 1, "trend at start: fast above slow"
        if cf < cs and self.p["ALLOW_SHORT"]:
            return -1, "trend at start: fast below slow"
        return 0, ""
