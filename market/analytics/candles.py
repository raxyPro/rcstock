"""Major candlestick patterns, vectorised in pandas (no TA-Lib needed).

detect(bars) -> DataFrame [pos, pattern, direction]  (pos = row position in `bars`)
Works the same on daily, weekly and monthly bars.

Definitions (body = |close-open|, range = high-low, avg_body = mean body of the previous 10 bars):
  Trend context = close before the pattern vs close 5 bars earlier (down / up).
  DOJI               body <= 10% of range
  DRAGONFLY_DOJI     doji, upper shadow <= 10%, lower shadow >= 60% of range        (bull)
  GRAVESTONE_DOJI    doji, lower shadow <= 10%, upper shadow >= 60% of range        (bear)
  HAMMER             lower shadow >= 2x body, upper <= 15% of range, after a downtrend (bull)
  HANGING_MAN        same shape after an uptrend                                     (bear)
  INVERTED_HAMMER    upper shadow >= 2x body, lower <= 15% of range, after downtrend (bull)
  SHOOTING_STAR      same shape after an uptrend                                     (bear)
  BULL/BEAR_MARUBOZU body >= 90% of range and >= avg_body
  BULL_ENGULFING     downtrend, red bar then green body fully covering it            (bull)
  BEAR_ENGULFING     uptrend, green bar then red body fully covering it              (bear)
  BULL_HARAMI        downtrend, long red bar then small green body inside it         (bull)
  BEAR_HARAMI        uptrend, long green bar then small red body inside it           (bear)
  PIERCING_LINE      downtrend, long red, green opens below its close, closes above its midpoint (bull)
  DARK_CLOUD_COVER   uptrend, long green, red opens above its close, closes below its midpoint  (bear)
  MORNING_STAR       downtrend, long red, small-body star below, green closing above bar-1 midpoint (bull)
  EVENING_STAR       uptrend, long green, small-body star above, red closing below bar-1 midpoint  (bear)
  THREE_WHITE_SOLDIERS  downtrend, 3 rising green bars, each opening inside the prior body, small upper shadows (bull)
  THREE_BLACK_CROWS     uptrend, 3 falling red bars, each opening inside the prior body, small lower shadows  (bear)
"""
import numpy as np
import pandas as pd

DIRECTION = {
    "DOJI": "NEUTRAL", "DRAGONFLY_DOJI": "BULL", "GRAVESTONE_DOJI": "BEAR",
    "HAMMER": "BULL", "HANGING_MAN": "BEAR", "INVERTED_HAMMER": "BULL", "SHOOTING_STAR": "BEAR",
    "BULL_MARUBOZU": "BULL", "BEAR_MARUBOZU": "BEAR",
    "BULL_ENGULFING": "BULL", "BEAR_ENGULFING": "BEAR", "BULL_HARAMI": "BULL", "BEAR_HARAMI": "BEAR",
    "PIERCING_LINE": "BULL", "DARK_CLOUD_COVER": "BEAR",
    "MORNING_STAR": "BULL", "EVENING_STAR": "BEAR",
    "THREE_WHITE_SOLDIERS": "BULL", "THREE_BLACK_CROWS": "BEAR",
}


def detect(bars: pd.DataFrame) -> pd.DataFrame:
    b = bars.reset_index(drop=True)
    O, H, L, C = (b[c].astype(float) for c in ("open", "high", "low", "close"))
    body = (C - O).abs()
    rng = H - L
    upper = H - np.maximum(O, C)
    lower = np.minimum(O, C) - L
    avg = body.rolling(10, min_periods=5).mean().shift(1)
    bull, bear = C > O, C < O
    has_rng = rng > 0
    long_ = body >= avg

    def s(x, k):
        return x.shift(k)

    def trend(k):                       # trend leading into bar t-k
        return s(C, k + 1) < s(C, k + 6), s(C, k + 1) > s(C, k + 6)

    down1, up1 = trend(0)
    down2, up2 = trend(1)
    down3, up3 = trend(2)
    O1, C1, body1, bull1, bear1, long1 = s(O, 1), s(C, 1), s(body, 1), s(bull, 1), s(bear, 1), s(long_, 1)
    O2, C2, body2, bull2, bear2, long2 = s(O, 2), s(C, 2), s(body, 2), s(bull, 2), s(bear, 2), s(long_, 2)
    bull1, bear1, long1 = bull1.fillna(False).astype(bool), bear1.fillna(False).astype(bool), long1.fillna(False).astype(bool)
    bull2, bear2, long2 = bull2.fillna(False).astype(bool), bear2.fillna(False).astype(bool), long2.fillna(False).astype(bool)
    mid1, mid2 = (O1 + C1) / 2, (O2 + C2) / 2

    doji = has_rng & (body <= 0.1 * rng)
    dragonfly = doji & (upper <= 0.1 * rng) & (lower >= 0.6 * rng)
    gravestone = doji & (lower <= 0.1 * rng) & (upper >= 0.6 * rng)
    hammer_shape = has_rng & ~doji & (lower >= 2 * body) & (upper <= 0.15 * rng)
    inv_shape = has_rng & ~doji & (upper >= 2 * body) & (lower <= 0.15 * rng)
    marubozu = has_rng & (body >= 0.9 * rng) & long_
    star_small = body1 <= 0.3 * body2
    soldier = lambda bo, up_, a: (bo >= 0.5 * a) & (up_ <= 0.3 * bo)

    p = {
        "DOJI": doji & ~dragonfly & ~gravestone,
        "DRAGONFLY_DOJI": dragonfly,
        "GRAVESTONE_DOJI": gravestone,
        "HAMMER": hammer_shape & down1,
        "HANGING_MAN": hammer_shape & up1,
        "INVERTED_HAMMER": inv_shape & down1,
        "SHOOTING_STAR": inv_shape & up1,
        "BULL_MARUBOZU": marubozu & bull,
        "BEAR_MARUBOZU": marubozu & bear,
        "BULL_ENGULFING": down2 & bear1 & bull & (O <= C1) & (C >= O1) & (body > body1),
        "BEAR_ENGULFING": up2 & bull1 & bear & (O >= C1) & (C <= O1) & (body > body1),
        "BULL_HARAMI": down2 & bear1 & long1 & bull & (O >= C1) & (C <= O1) & (body <= 0.6 * body1),
        "BEAR_HARAMI": up2 & bull1 & long1 & bear & (O <= C1) & (C >= O1) & (body <= 0.6 * body1),
        "PIERCING_LINE": down2 & bear1 & long1 & bull & (O < C1) & (C > mid1) & (C < O1),
        "DARK_CLOUD_COVER": up2 & bull1 & long1 & bear & (O > C1) & (C < mid1) & (C > O1),
        "MORNING_STAR": down3 & bear2 & long2 & star_small & (np.minimum(O1, C1) < C2) & bull & (C > mid2),
        "EVENING_STAR": up3 & bull2 & long2 & star_small & (np.maximum(O1, C1) > C2) & bear & (C < mid2),
        "THREE_WHITE_SOLDIERS": down3 & bull & bull1 & bull2 & (C > C1) & (C1 > C2)
            & (O > O1) & (O < C1) & (O1 > O2) & (O1 < C2)
            & soldier(body, upper, avg) & soldier(body1, s(upper, 1), avg) & soldier(body2, s(upper, 2), avg),
        "THREE_BLACK_CROWS": up3 & bear & bear1 & bear2 & (C < C1) & (C1 < C2)
            & (O < O1) & (O > C1) & (O1 < O2) & (O1 > C2)
            & soldier(body, lower, avg) & soldier(body1, s(lower, 1), avg) & soldier(body2, s(lower, 2), avg),
    }
    rows = []
    for name, mask in p.items():
        for pos in np.flatnonzero(mask.fillna(False).to_numpy(dtype=bool)):
            rows.append((int(pos), name, DIRECTION[name]))
    return pd.DataFrame(rows, columns=["pos", "pattern", "direction"])
