"""agentTradeHour - hourly alerts and long / short trades on 50 SMA, hammer and your support / resistance

Works on hourly candles (tblcm_min) for the stocks in agenthr.json. At every hourly close, per stock:
ALERTS (one line each). Candle patterns trade in the direction of the trend before them (N candles, 15:15 skipped)
and count only when the candle range (high - low) / close >= candle_min_range_pct (global, default 1 %):
  HAMMER          long lower leg after a fall  -> LONG,  stop = candle low
  HANGING_MAN     long lower leg after a rise  -> SHORT, stop = candle high
  SHOOTING_STAR   long upper leg after a rise  -> SHORT, stop = candle high
  INVERTED_HAMMER long upper leg after a fall  -> LONG,  stop = candle low
  DOJI            long-legged doji (both legs) after a fall -> LONG (stop low), after a rise -> SHORT (stop high)
  MOVE          candle moved >= move % up or down (09:15 skipped)
  SMA_CROSS     close crossed the 50 SMA up or down
  SR_BREAK      after an up-cross of the 50 SMA, close breaks above your RESISTANCE line -> LONG
                after a down-cross of the 50 SMA, close breaks below your SUPPORT line   -> SHORT
                (lines = the support / resistance you set on the stock page)
  SMA_TOUCH     candle shadow touches the 50 SMA or comes within touch % of it (support / resistance on SMA)
EXITS (checked on the hourly close, from the candle after entry)
  LONG : close below the entry candle low, close crosses below the 50 SMA, or loss >= max_loss %
  SHORT: close above the entry candle high, close crosses above the 50 SMA, or loss >= max_loss %
  Profit is booked manually (Close button). Entry / exit price = candle close.
All numbers are in agenthr.json.
"""
import numpy as np


def prepare(df, p):
    n = int(p.get("sma", {}).get("length", 50))
    df["sma"] = df["cls"].rolling(n).mean()
    return df


def _on(p, name):
    return p.get("alerts", {}).get(name, {})


def _tm(ts):
    return f"{ts:%H:%M}"


def _hammer(o, h, l, c, cfg, inverted=False):
    rng = h - l
    if rng <= 0 or rng / c * 100 < float(cfg.get("min_range_pct", 0.2)):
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
    if rng <= 0 or rng / c * 100 < float(cfg.get("min_range_pct", 0.2)):
        return False
    body = abs(c - o)
    lower = min(o, c) - l
    upper = h - max(o, c)
    each = rng * float(cfg.get("each_shadow_min_pct_of_range", 35)) / 100
    return body <= rng * float(cfg.get("body_max_pct_of_range", 10)) / 100 and lower >= each and upper >= each


def on_bar(ctx):
    a, i, p, sym, tr = ctx["a"], ctx["i"], ctx["p"], ctx["sym"], ctx["trade"]
    o, h, l, c, sma, ts = a["opn"], a["hgh"], a["low"], a["cls"], a["sma"], a["ts"]
    alerts, entry, exit_ = [], None, None
    if i < 1 or np.isnan(sma[i]) or np.isnan(sma[i - 1]):
        return {}
    t = _tm(ts[i])
    trade_cfg = p.get("trade", {})

    # ---------------- exits (open trade, from the candle after entry)
    if tr:
        ex = p.get("exit", {})
        e = float(tr["entry_px"])
        long_ = tr["side"] == "LONG"
        loss = (e - c[i]) / e * 100 if long_ else (c[i] - e) / e * 100
        if ex.get("entry_candle_stop", True) and tr["sl"] is not None and (
                (long_ and c[i] < float(tr["sl"])) or (not long_ and c[i] > float(tr["sl"]))):
            exit_ = {"reason": f"close {c[i]:.2f} {'below' if long_ else 'above'} entry candle "
                               f"{'low' if long_ else 'high'} {float(tr['sl']):.2f}"}
        elif ex.get("sma_cross", True) and (
                (long_ and c[i - 1] >= sma[i - 1] and c[i] < sma[i]) or
                (not long_ and c[i - 1] <= sma[i - 1] and c[i] > sma[i])):
            exit_ = {"reason": f"50 SMA {'bearish' if long_ else 'bullish'} cross (SMA {sma[i]:.2f})"}
        elif loss >= float(ex.get("max_loss_pct", 2.0)):
            exit_ = {"reason": f"loss {loss:.2f}% >= {ex.get('max_loss_pct', 2.0)}%"}

    # ---------------- 1. candle patterns, direction from the trend before them (prior_trend_bars)
    #   lower long leg (hammer shape):  after fall = HAMMER -> LONG,          after rise = HANGING_MAN -> SHORT
    #   upper long leg (star shape):    after rise = SHOOTING_STAR -> SHORT,  after fall = INVERTED_HAMMER -> LONG
    #   long-legged doji (both legs):   after fall = DOJI -> LONG,            after rise = DOJI -> SHORT
    #   stop loss: LONG = candle low, SHORT = candle high
    pats = [
        ("hammer", lambda cfg: _hammer(o[i], h[i], l[i], c[i], cfg), "HAMMER", "HANGING_MAN"),
        ("shooting_star", lambda cfg: _hammer(o[i], h[i], l[i], c[i], cfg, inverted=True), "INVERTED_HAMMER", "SHOOTING_STAR"),
        ("doji", lambda cfg: _doji(o[i], h[i], l[i], c[i], cfg), "DOJI", "DOJI"),
    ]
    glob = float(p.get("alerts", {}).get("candle_min_range_pct", 1.0))
    for name, shape, after_fall, after_rise in pats:
        cfg = dict(_on(p, name))
        cfg.setdefault("min_range_pct", glob)          # global minimum (high - low) / close %, per pattern can override
        if not cfg.get("enabled", True) or t in cfg.get("skip_times", ["15:15"]):
            continue
        nb = int(cfg.get("prior_trend_bars", cfg.get("prior_fall_bars", 5)))
        if i <= nb or not shape(cfg):
            continue
        if c[i - 1] < c[i - 1 - nb] and cfg.get("after_fall", True):
            side, kind, sl, word = "LONG", after_fall, l[i], "fall"
        elif c[i - 1] > c[i - 1 - nb] and cfg.get("after_rise", True):
            side, kind, sl, word = "SHORT", after_rise, h[i], "rise"
        else:
            continue
        alerts.append({"kind": kind, "side": side, "price": c[i],
                       "msg": f"{kind.replace('_', ' ').title()} after {word} ({nb} candles) -> {side}, "
                              f"stop = {'low' if side == 'LONG' else 'high'} {sl:.2f}"})
        if cfg.get("trade", True) and entry is None:
            entry = {"side": side, "sl": round(float(sl), 2), "kind": kind, "reason": f"{kind.lower()}, stop {sl:.2f}"}

    # ---------------- 2. hourly move
    cfg = _on(p, "move")
    if cfg.get("enabled", True) and t not in cfg.get("skip_times", ["09:15"]):
        base = o[i] if cfg.get("basis", "prev_close") == "open" else c[i - 1]
        chg = (c[i] / base - 1) * 100
        lim = float(cfg.get("min_move_pct", 0.5))
        d = cfg.get("direction", "both")
        if chg >= lim and d in ("both", "up"):
            alerts.append({"kind": "MOVE", "side": "UP", "price": c[i], "msg": f"Hourly move +{chg:.2f}%"})
        elif chg <= -lim and d in ("both", "down"):
            alerts.append({"kind": "MOVE", "side": "DOWN", "price": c[i], "msg": f"Hourly move {chg:.2f}%"})

    # ---------------- 3. SMA cross
    up_x = c[i - 1] <= sma[i - 1] and c[i] > sma[i]
    dn_x = c[i - 1] >= sma[i - 1] and c[i] < sma[i]
    cfg = _on(p, "sma_cross")
    if cfg.get("enabled", True):
        d = cfg.get("direction", "both")
        if up_x and d in ("both", "up"):
            alerts.append({"kind": "SMA_CROSS", "side": "UP", "price": c[i], "msg": f"Close crossed above 50 SMA {sma[i]:.2f}"})
        if dn_x and d in ("both", "down"):
            alerts.append({"kind": "SMA_CROSS", "side": "DOWN", "price": c[i], "msg": f"Close crossed below 50 SMA {sma[i]:.2f}"})

    # ---------------- 4. SMA cross, then break of your resistance / support
    cfg = _on(p, "sr_break")
    if cfg.get("enabled", True) and ctx["levels"]:
        lb = int(cfg.get("cross_lookback_bars", 35))
        lo = max(1, i - lb)
        seg_c, seg_s = c[lo - 1:i + 1], sma[lo - 1:i + 1]
        crossed_up = any(seg_c[k - 1] <= seg_s[k - 1] and seg_c[k] > seg_s[k] for k in range(1, len(seg_c)))
        crossed_dn = any(seg_c[k - 1] >= seg_s[k - 1] and seg_c[k] < seg_s[k] for k in range(1, len(seg_c)))
        for lv in ctx["levels"]:
            x = float(lv["price"])
            if lv["kind"] == "R" and crossed_up and c[i] > sma[i] and c[i - 1] <= x < c[i]:
                alerts.append({"kind": "SR_BREAK", "side": "LONG", "price": c[i],
                               "msg": f"After 50 SMA up-cross, close broke resistance {x:.2f}"})
                if cfg.get("trade", True) and entry is None:
                    entry = {"side": "LONG", "sl": round(float(l[i]), 2), "kind": "SR_BREAK",
                             "reason": f"SMA up-cross + resistance {x:.2f} break"}
            if lv["kind"] == "S" and crossed_dn and c[i] < sma[i] and c[i - 1] >= x > c[i]:
                alerts.append({"kind": "SR_BREAK", "side": "SHORT", "price": c[i],
                               "msg": f"After 50 SMA down-cross, close broke support {x:.2f}"})
                if cfg.get("trade", True) and entry is None:
                    entry = {"side": "SHORT", "sl": round(float(h[i]), 2), "kind": "SR_BREAK",
                             "reason": f"SMA down-cross + support {x:.2f} break"}

    # ---------------- 5. shadow touches the SMA (alert only)
    cfg = _on(p, "sma_touch")
    if cfg.get("enabled", True):
        tol = sma[i] * float(cfg.get("touch_pct", 0.10)) / 100
        d = cfg.get("direction", "both")
        if d in ("both", "support") and c[i] > sma[i] and min(o[i], c[i]) > sma[i] and l[i] <= sma[i] + tol:
            alerts.append({"kind": "SMA_TOUCH", "side": "UP", "price": c[i],
                           "msg": f"Lower shadow {l[i]:.2f} touched 50 SMA {sma[i]:.2f} (support)"})
        if d in ("both", "resistance") and c[i] < sma[i] and max(o[i], c[i]) < sma[i] and h[i] >= sma[i] - tol:
            alerts.append({"kind": "SMA_TOUCH", "side": "DOWN", "price": c[i],
                           "msg": f"Upper shadow {h[i]:.2f} touched 50 SMA {sma[i]:.2f} (resistance)"})

    if entry is not None:
        if (entry["side"] == "LONG" and not trade_cfg.get("allow_long", True)) or \
                (entry["side"] == "SHORT" and not trade_cfg.get("allow_short", True)):
            entry = None
    return {"alerts": alerts, "entry": entry, "exit": exit_}
