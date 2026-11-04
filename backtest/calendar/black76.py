"""
Black-76 pricing on futures (F), implied vol by Brent's method, and realised vol.

    price(F, K, T, r, sigma, "CE"|"PE")   discounted Black-76 premium
    implied_vol(price, F, K, T, r, typ)   sigma or nan (price outside no-arbitrage bounds)
    realised_vol(closes, n)               N-day log-return stdev x sqrt(252)
"""
from __future__ import annotations

import math

import numpy as np

try:
    from scipy.optimize import brentq as _brentq
except ImportError:            # pip install scipy - this fallback is plain bisection
    _brentq = None

SQRT2 = math.sqrt(2.0)
VOL_LO, VOL_HI = 1e-4, 5.0


def _ncdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / SQRT2))


def price(F: float, K: float, T: float, r: float, sigma: float, typ: str) -> float:
    df = math.exp(-r * T)
    if T <= 0 or sigma <= 0:
        intr = max(F - K, 0.0) if typ == "CE" else max(K - F, 0.0)
        return df * intr
    sd = sigma * math.sqrt(T)
    d1 = (math.log(F / K) + 0.5 * sd * sd) / sd
    d2 = d1 - sd
    if typ == "CE":
        return df * (F * _ncdf(d1) - K * _ncdf(d2))
    return df * (K * _ncdf(-d2) - F * _ncdf(-d1))


def implied_vol(px: float, F: float, K: float, T: float, r: float, typ: str) -> float:
    if not (px and px > 0 and F > 0 and K > 0 and T > 0):
        return float("nan")
    lo_px = price(F, K, T, r, VOL_LO, typ)
    hi_px = price(F, K, T, r, VOL_HI, typ)
    if not (lo_px < px < hi_px):
        return float("nan")
    f = lambda s: price(F, K, T, r, s, typ) - px
    if _brentq is not None:
        try:
            return _brentq(f, VOL_LO, VOL_HI, xtol=1e-6, maxiter=200)
        except ValueError:
            return float("nan")
    lo, hi = VOL_LO, VOL_HI
    for _ in range(100):
        mid = 0.5 * (lo + hi)
        if f(mid) > 0:
            hi = mid
        else:
            lo = mid
        if hi - lo < 1e-6:
            break
    return 0.5 * (lo + hi)


def realised_vol(closes, n: int = 20) -> float:
    """Annualised stdev of the last n daily log returns (needs n+1 closes)."""
    c = np.asarray([x for x in closes if x and x > 0], dtype=float)
    if len(c) < n + 1:
        return float("nan")
    lr = np.diff(np.log(c[-(n + 1):]))
    return float(np.std(lr, ddof=1) * math.sqrt(252))
