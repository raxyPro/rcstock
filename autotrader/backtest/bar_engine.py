"""
Bar backtest engine: walks candles in order, asks the strategy for its target position
after each completed candle, and fills the change.

No look-ahead: the signal uses the candle's close; with FILL="next_open" (default) the
order fills at the NEXT candle's open, which is what a live system can actually get.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field

from .bars import Bar, norm_tf
from .costs import COST_PROFILES, fill_charges

ENGINE_DEFAULTS = {
    "TIMEFRAME": "1d",          # 15m | 60m | 1d  (also 5m, 30m)
    "QTY": 65,                  # 1 Nifty lot
    "FILL": "next_open",        # next_open | close
    "SLIPPAGE_PCT": 0.01,       # per fill, % of price
    "COST_PROFILE": "futures",  # futures | equity_delivery | equity_intraday | none
    "SQUARE_OFF_EOD": False,    # intraday timeframes: flatten at the day's last candle
}


@dataclass
class Trade:
    side: str                    # long | short
    entry_time: dt.datetime
    entry_price: float
    qty: int
    entry_reason: str
    exit_time: dt.datetime | None = None
    exit_price: float | None = None
    exit_reason: str = ""
    charges: float = 0.0
    bars_held: int = 0

    @property
    def points(self) -> float:
        if self.exit_price is None:
            return 0.0
        return (self.exit_price - self.entry_price) * (1 if self.side == "long" else -1)

    @property
    def gross(self) -> float:
        return round(self.points * self.qty, 2)

    @property
    def net(self) -> float:
        return round(self.gross - self.charges, 2)


@dataclass
class BarResult:
    trades: list[Trade] = field(default_factory=list)
    equity: list[tuple[dt.datetime, float]] = field(default_factory=list)   # (bar time, MTM equity after charges)
    bars: int = 0
    bars_in_market: int = 0
    first_bar: Bar | None = None
    last_bar: Bar | None = None
    buy_hold_net: float = 0.0
    buy_hold_equity: list[tuple[dt.datetime, float]] = field(default_factory=list)
    params: dict = field(default_factory=dict)


def run_bars(bars: list[Bar], strategy, params: dict, start: dt.date, end: dt.date) -> BarResult:
    p = {**ENGINE_DEFAULTS, **params}
    tf = norm_tf(p["TIMEFRAME"])
    qty = int(p["QTY"])
    slip = float(p["SLIPPAGE_PCT"]) / 100
    rates = COST_PROFILES[p["COST_PROFILE"]]
    next_open = p["FILL"] == "next_open"
    eod = bool(p["SQUARE_OFF_EOD"]) and tf != "1d"

    res = BarResult(params={**p, **strategy.p})
    closes: list[float] = []
    pos, trade, pending = 0, None, None
    realized = 0.0
    started = False

    def fill(side_sign: int, price: float, when: dt.datetime) -> tuple[float, float]:
        px = round(price * (1 + side_sign * slip), 2)
        return px, fill_charges("buy" if side_sign > 0 else "sell", px, qty, rates)

    def change(target: int, price: float, when: dt.datetime, reason: str):
        nonlocal pos, trade, realized
        if target == pos:
            return
        if trade is not None:                                   # close current
            px, ch = fill(-1 if trade.side == "long" else +1, price, when)
            trade.exit_time, trade.exit_price, trade.exit_reason = when, px, reason
            trade.charges = round(trade.charges + ch, 2)
            realized += trade.net
            res.trades.append(trade)
            trade = None
        if target != 0:                                         # open new
            px, ch = fill(+1 if target > 0 else -1, price, when)
            trade = Trade("long" if target > 0 else "short", when, px, qty, reason, charges=round(ch, 2))
        pos = target

    in_test = [b for b in bars if start <= b.t.date() <= end]
    if not in_test:
        return res
    res.first_bar, res.last_bar = in_test[0], in_test[-1]
    bh_px = round(in_test[0].o * (1 + slip), 2)
    bh_ch = fill_charges("buy", bh_px, qty, rates)

    for i, bar in enumerate(bars):
        if bar.t.date() > end:
            break
        live = bar.t.date() >= start

        # 1) fill the order signalled on the previous candle at this candle's open
        if pending is not None and live:
            change(pending[0], bar.o, bar.t, pending[1])
            pending = None

        closes.append(bar.c)
        if not live:
            continue

        if not started:
            started = True
            if getattr(strategy, "p", {}).get("ENTER_ON_START") and hasattr(strategy, "initial_target") \
                    and len(closes) >= strategy.warmup_bars:
                tgt, why = strategy.initial_target(closes)
                if tgt != 0:
                    if next_open:
                        pending = (tgt, why)
                    else:
                        change(tgt, bar.c, bar.t, why)

        # 2) strategy decision on this completed candle
        if len(closes) >= strategy.warmup_bars:
            tgt, why = strategy.target(closes, pos if pending is None else pending[0])
            if tgt != (pos if pending is None else pending[0]):
                if next_open:
                    pending = (tgt, why)
                else:
                    change(tgt, bar.c, bar.t, why)

        # 3) optional end-of-day square-off for intraday timeframes
        last_of_day = i + 1 >= len(bars) or bars[i + 1].t.date() != bar.t.date()
        if eod and last_of_day:
            pending = None
            change(0, bar.c, bar.t, "end-of-day square-off")

        if trade is not None:
            trade.bars_held += 1
            res.bars_in_market += 1
        res.bars += 1
        open_pnl = 0.0
        if trade is not None:
            open_pnl = (bar.c - trade.entry_price) * qty * (1 if trade.side == "long" else -1) - trade.charges
        res.equity.append((bar.t, round(realized + open_pnl, 2)))
        res.buy_hold_equity.append((bar.t, round((bar.c - bh_px) * qty - bh_ch, 2)))

    if trade is not None:                                       # close at the end of the test
        change(0, res.last_bar.c, res.last_bar.t, "end of backtest")
        if res.equity:
            res.equity[-1] = (res.equity[-1][0], round(realized, 2))

    # buy & hold benchmark: same qty, first open -> last close, same charges
    f0, f1 = res.first_bar, res.last_bar
    b_px, b_ch = fill(+1, f0.o, f0.t)
    s_px, s_ch = fill(-1, f1.c, f1.t)
    res.buy_hold_net = round((s_px - b_px) * qty - b_ch - s_ch, 2)
    return res
