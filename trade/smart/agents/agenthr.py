"""agentTradeHour - hourly ALERTS only (no auto trade): S/R body break, 50 SMA touch, move, range, candle patterns

Works on hourly candles (tblcm_min, 15:15 candle ignored) for the stocks in agenthr.json. At every hourly close,
per stock, one line per alert. The agent never trades by itself: on an alert you press Buy or Sell (price you type,
pre-filled) and close the trade yourself - there is no automatic exit.
ALERTS (all numbers in agenthr.json)
  SR_BREAK    first candle whose BODY (open and close) is above one of your RESISTANCE lines  -> UP
              first candle whose BODY is below one of your SUPPORT lines                       -> DOWN
              (lines = S1 S2 R1 R2 / support-resistance set on the Stocks or stock page)
  SMA_TOUCH   lower shadow touches the 50 SMA (or within touch %) with the body above it = support  -> UP
              upper shadow touches the 50 SMA with the body below it = resistance                    -> DOWN
              only when the candle range (high - low) / close >= min_range_pct (1 %)
  MOVE        close >= move % above / below the previous close (1 %), 09:15 skipped
  RANGE       candle range (high - low) / close >= range % (1.5 %); UP if green, DOWN if red
  Patterns    only when the candle range >= candle_min_range_pct (1 %); direction from the trend before them:
              HAMMER (long lower leg after a fall, low at / below the 50 SMA + 0.10 %) UP, HANGING_MAN (long lower leg after a rise) DOWN,
              SHOOTING_STAR (long upper leg after a rise) DOWN, INVERTED_HAMMER (long upper leg after a fall) UP,
              DOJI (long legs both sides) after a fall UP / after a rise DOWN
"""
import numpy as np


def prepare(df, p):
    n = int(p.get("sma", {}).get("length", 50))
    df["sma"] = df["cls"].rolling(n).mean()
    return df


def _on(p, name):
    return p.get("alerts", {}).get(name, {})


def _range_pct(h, l, c):
    return (h - l) / c * 100 if c else 0


def _hammer(o, h, l, c, cfg, inverted=False):
    rng = h - l
    if rng <= 0 or _range_pct(h, l, c) < float(cfg.get("min_range_pct", 1.0)):
        return False
    body = abs(c - o)
    lower = min(o, c) - l
    upper = h - max(o, c)
    if inverted:
        lower, upper = upper, lower
    return (body <= rng * float(cfg.get("body_max_pct_of_range", 35)) / 100
            and lower >= body * float(cfg.get("shadow_min_x_body", 2.0))
            and lower >= rng * float(cfg.get("shadow_min_pct_of_range", 55)) / 100
            and upper <= rng * float(cfg.get("other_shadow_max_pct_of_range", 15)) / 100)


def _doji(o, h, l, c, cfg):
    """Long-legged doji: tiny body, long shadow on BOTH sides."""
    rng = h - l
    if rng <= 0 or _range_pct(h, l, c) < float(cfg.get("min_range_pct", 1.0)):
        return False
    body = abs(c - o)
    each = rng * float(cfg.get("each_shadow_min_pct_of_range", 35)) / 100
    return (body <= rng * float(cfg.get("body_max_pct_of_range", 10)) / 100
            and min(o, c) - l >= each and h - max(o, c) >= each)


def on_bar(ctx):
    a, i, p = ctx["a"], ctx["i"], ctx["p"]
    o, h, l, c, sma, ts = a["opn"], a["hgh"], a["low"], a["cls"], a["sma"], a["ts"]
    if i < 1:
        return {}
    alerts = []
    t = f"{ts[i]:%H:%M}"
    rng = _range_pct(h[i], l[i], c[i])
    up_candle = c[i] >= o[i]

    # ---------------- 1. S / R break by the candle BODY (your lines)
    cfg = _on(p, "sr_break")
    if cfg.get("enabled", True) and ctx["levels"] and t not in cfg.get("skip_times", []):
        full = cfg.get("require_full_body", True)
        lo_b, hi_b = min(o[i], c[i]), max(o[i], c[i])
        plo_b, phi_b = min(o[i - 1], c[i - 1]), max(o[i - 1], c[i - 1])
        for lv in ctx["levels"]:
            x = float(lv["price"])
            if lv["kind"] == "R" and cfg.get("resistance", True):
                now_above = (lo_b > x) if full else (c[i] > x)
                was_above = (plo_b > x) if full else (c[i - 1] > x)
                if now_above and not was_above:
                    alerts.append({"kind": "SR_BREAK", "side": "UP", "price": c[i],
                                   "msg": f"Body above resistance {x:.2f} (open {o[i]:.2f}, close {c[i]:.2f})"})
            if lv["kind"] == "S" and cfg.get("support", True):
                now_below = (hi_b < x) if full else (c[i] < x)
                was_below = (phi_b < x) if full else (c[i - 1] < x)
                if now_below and not was_below:
                    alerts.append({"kind": "SR_BREAK", "side": "DOWN", "price": c[i],
                                   "msg": f"Body below support {x:.2f} (open {o[i]:.2f}, close {c[i]:.2f})"})

    # ---------------- 2. shadow touches the 50 SMA (support / resistance), candle range >= min_range_pct
    cfg = _on(p, "sma_touch")
    if cfg.get("enabled", True) and not np.isnan(sma[i]) and t not in cfg.get("skip_times", []) \
            and rng >= float(cfg.get("min_range_pct", 1.0)):
        tol = sma[i] * float(cfg.get("touch_pct", 0.10)) / 100
        d = cfg.get("direction", "both")
        if d in ("both", "support") and min(o[i], c[i]) > sma[i] and l[i] <= sma[i] + tol:
            alerts.append({"kind": "SMA_TOUCH", "side": "UP", "price": c[i],
                           "msg": f"Lower shadow {l[i]:.2f} on 50 SMA {sma[i]:.2f} (support), range {rng:.2f}%"})
        if d in ("both", "resistance") and max(o[i], c[i]) < sma[i] and h[i] >= sma[i] - tol:
            alerts.append({"kind": "SMA_TOUCH", "side": "DOWN", "price": c[i],
                           "msg": f"Upper shadow {h[i]:.2f} on 50 SMA {sma[i]:.2f} (resistance), range {rng:.2f}%"})

    # ---------------- 3. move vs previous close
    cfg = _on(p, "move")
    if cfg.get("enabled", True) and t not in cfg.get("skip_times", ["09:15"]):
        base = o[i] if cfg.get("basis", "prev_close") == "open" else c[i - 1]
        chg = (c[i] / base - 1) * 100
        lim = float(cfg.get("min_move_pct", 1.0))
        d = cfg.get("direction", "both")
        if chg >= lim and d in ("both", "up"):
            alerts.append({"kind": "MOVE", "side": "UP", "price": c[i], "msg": f"Hourly move +{chg:.2f}%"})
        elif chg <= -lim and d in ("both", "down"):
            alerts.append({"kind": "MOVE", "side": "DOWN", "price": c[i], "msg": f"Hourly move {chg:.2f}%"})

    # ---------------- 4. candle range (high - low)
    cfg = _on(p, "range")
    if cfg.get("enabled", True) and t not in cfg.get("skip_times", []) and rng >= float(cfg.get("min_range_pct", 1.5)):
        d = cfg.get("direction", "both")
        if (up_candle and d in ("both", "up")) or (not up_candle and d in ("both", "down")):
            alerts.append({"kind": "RANGE", "side": "UP" if up_candle else "DOWN", "price": c[i],
                           "msg": f"Candle range {rng:.2f}% (high {h[i]:.2f} - low {l[i]:.2f}), {'green' if up_candle else 'red'}"})

    # ---------------- 5. candle patterns (range >= candle_min_range_pct), direction from the trend before them
    pats = [
        ("hammer", lambda cfg: _hammer(o[i], h[i], l[i], c[i], cfg), "HAMMER", "HANGING_MAN"),
        ("shooting_star", lambda cfg: _hammer(o[i], h[i], l[i], c[i], cfg, inverted=True), "INVERTED_HAMMER", "SHOOTING_STAR"),
        ("doji", lambda cfg: _doji(o[i], h[i], l[i], c[i], cfg), "DOJI", "DOJI"),
    ]
    glob = float(p.get("alerts", {}).get("candle_min_range_pct", 1.0))
    for name, shape, after_fall, after_rise in pats:
        cfg = dict(_on(p, name))
        cfg.setdefault("min_range_pct", glob)
        if not cfg.get("enabled", True) or t in cfg.get("skip_times", []):
            continue
        nb = int(cfg.get("prior_trend_bars", 5))
        if i <= nb or not shape(cfg):
            continue
        if c[i - 1] < c[i - 1 - nb] and cfg.get("after_fall", True):
            side, kind, word = "UP", after_fall, "fall"
            if kind == "HAMMER" and cfg.get("only_below_or_on_sma", True):
                # hammer only when it is below the 50 SMA or its low touches it (low <= SMA + sma_touch_pct %)
                if np.isnan(sma[i]) or l[i] > sma[i] * (1 + float(cfg.get("sma_touch_pct", 0.10)) / 100):
                    continue
        elif c[i - 1] > c[i - 1 - nb] and cfg.get("after_rise", True):
            side, kind, word = "DOWN", after_rise, "rise"
        else:
            continue
        alerts.append({"kind": kind, "side": side, "price": c[i],
                       "msg": f"{kind.replace('_', ' ').title()} after {word} ({nb} candles), range {rng:.2f}%, "
                              f"low {l[i]:.2f} high {h[i]:.2f}"})

    return {"alerts": alerts, "entry": None, "exit": None}
