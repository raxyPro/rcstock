"""
Backtest runner: replays each historical trading day through the SAME Engine and Strategy
classes that trade live, with a HistoricalBroker and a simulated clock.
"""
from __future__ import annotations

import datetime as dt
import logging
import types
from dataclasses import dataclass, field

from broker.base import BrokerError, RateLimitError
from core.clock import IST, SimClock
from core.engine import Engine
from core.position import Position

from .costs import fill_charges
from .data import DataSource
from .hist_broker import HistoricalBroker

log = logging.getLogger("bt")

# NSE moved Nifty weekly expiry from Thursday to Tuesday from 1 Sep 2025.
DEFAULT_EXPIRY_SCHEDULE = [("2000-01-01", 3), ("2025-09-01", 1)]


class BacktestAbort(BaseException):
    """Stops the whole run (data unavailable / API budget used). BaseException on purpose,
    so the engine's own error handling cannot swallow it."""


class _DayOver(BaseException):
    pass


class _BoundedClock(SimClock):
    """Simulated clock that refuses to run past the end of the trading day."""

    def __init__(self, start, hard_stop):
        super().__init__(start)
        self.hard_stop = hard_stop

    def sleep(self, seconds):
        super().sleep(seconds)
        if self.now() > self.hard_stop:
            raise _DayOver()


class MemoryStore:
    def __init__(self):
        self.d = {}

    def load(self, day):
        return self.d.get(day.isoformat())

    def save(self, pos):
        self.d[pos.date] = pos


class _GuardedSource(DataSource):
    """Turns data failures into BacktestAbort so no day is silently skipped."""

    def __init__(self, inner: DataSource, retries: int = 3):
        self.inner = inner
        self.retries = retries
        self.mem = {}

    def _call(self, key, fn):
        if key in self.mem:
            return self.mem[key]
        last = None
        for _ in range(self.retries):
            try:
                out = fn()
                self.mem[key] = out
                return out
            except RateLimitError as e:
                last = e
                if "daily" in str(e).lower() or "day" in str(e).lower():
                    break
                import time
                time.sleep(21)
            except BrokerError as e:
                last = e
        raise BacktestAbort(f"historical data unavailable: {last}")

    def spot(self, underlying, day):
        return self._call(("s", underlying, day), lambda: self.inner.spot(underlying, day))

    def option(self, c, day):
        return self._call(("o", c, day), lambda: self.inner.option(c, day))


@dataclass
class DayResult:
    date: dt.date
    status: str
    reason: str = ""
    expiry: dt.date | None = None
    strike: int | None = None
    spot_entry: float | None = None
    entry_time: str = ""
    exit_time: str = ""
    credit: float = 0.0
    gross: float = 0.0
    charges: float = 0.0
    net: float = 0.0
    worst_mtm: float = 0.0
    best_mtm: float = 0.0
    legs: list = field(default_factory=list)
    fills: list = field(default_factory=list)


def make_cfg(settings_module, overrides: dict) -> types.SimpleNamespace:
    base = {k: getattr(settings_module, k) for k in dir(settings_module) if k.isupper()}
    base.update(overrides)
    base["MODE"] = "backtest"
    base["KILL_FILE"] = "__no_kill_file_in_backtest__"
    base["EXPIRY_OVERRIDE"] = None
    base.setdefault("BACKTEST_POLL_SECONDS", 60)
    base["POLL_SECONDS"] = base["BACKTEST_POLL_SECONDS"]
    base["STALE_QUOTE_EXIT_SECONDS"] = max(base.get("STALE_QUOTE_EXIT_SECONDS", 120), 3 * base["POLL_SECONDS"])
    return types.SimpleNamespace(**base)


def expiry_weekday_for(day: dt.date, schedule) -> int:
    wd = schedule[0][1]
    for start, w in schedule:
        if day >= dt.date.fromisoformat(start):
            wd = w
    return wd


def weekdays(start: dt.date, end: dt.date):
    d = start
    while d <= end:
        if d.weekday() < 5:
            yield d
        d += dt.timedelta(days=1)


class DataCalendar:
    """Trading days known from the data: a weekday with spot candles is a trading day."""

    def __init__(self, src, underlying):
        self.src, self.underlying = src, underlying

    def is_trading_day(self, d: dt.date) -> bool:
        return d.weekday() < 5 and bool(self.src.spot(self.underlying, d))


class Backtester:
    """Replays trading days through the live Engine.

    strategy: a strategy class taking cfg (old settings.py style), OR a factory
              callable(calendar) -> Strategy (strategy-file style). One strategy instance is
              used for the whole run, and the state store persists across days, so
              positional trades are carried from day to day exactly as live."""

    def __init__(self, cfg, strategy, source: DataSource, journal_path=None, progress=None, underlying=None):
        self.cfg = cfg
        self.src = _GuardedSource(source)
        self.underlying = underlying or cfg.UNDERLYING
        self.calendar = DataCalendar(self.src, self.underlying)
        if isinstance(strategy, type):
            self.strategy = strategy(cfg)
        else:
            self.strategy = strategy(self.calendar)
        self.journal_path = journal_path
        self.progress = progress or (lambda *a: None)
        self.schedule = getattr(cfg, "EXPIRY_SCHEDULE", DEFAULT_EXPIRY_SCHEDULE)
        self.store = MemoryStore()
        self._fills: dict[str, list] = {}
        self._mtm: dict[str, list] = {}
        self._reported: set[str] = set()
        self._days_seen: dict[str, int] = {}

    def run(self, start: dt.date, end: dt.date) -> tuple[list[DayResult], str | None]:
        results, aborted = [], None
        days = list(weekdays(start, end))
        last_key = None
        for i, day in enumerate(days, 1):
            try:
                r = self.run_day(day)
            except BacktestAbort as e:
                aborted = f"stopped at {day}: {e}"
                log.error(aborted)
                break
            if r is not None:
                results.append(r)
                last_key = r.date
            self.progress(i, len(days), day, r)
        # a positional trade still open when the test period ends
        for key, pos in self.store.d.items():
            if key not in self._reported and pos.legs and pos.open_legs():
                r = self._result(pos)
                r.status, r.reason = "open", "still open at end of backtest (marked to market)"
                results.append(r)
        return results, aborted

    def run_day(self, day: dt.date) -> DayResult | None:
        if not self.calendar.is_trading_day(day):
            return None                                   # holiday / no data
        self.cfg.EXPIRY_WEEKDAY = expiry_weekday_for(day, self.schedule)   # used by the settings.py straddle

        t0 = dt.datetime.combine(day, dt.time(9, 15), tzinfo=IST)
        clock = _BoundedClock(t0, dt.datetime.combine(day, dt.time(15, 35), tzinfo=IST))
        broker = HistoricalBroker(self.src, clock, getattr(self.cfg, "PAPER_SLIPPAGE_PCT", 0.5))
        engine = Engine(self.cfg, broker, self.strategy, clock, self.store)
        engine.journal = self.journal_path or engine.journal
        key = self.strategy.position_key(day).isoformat()

        error = None
        try:
            pos = engine.run()
        except _DayOver:
            pos = self.store.load(dt.date.fromisoformat(key))
            error = "position still open at 15:35 (no data to exit)"

        self._fills.setdefault(key, []).extend(broker.fills)
        if pos and pos.legs:
            self._days_seen[key] = self._days_seen.get(key, 0) + 1
            self._track_mtm(key, day, pos, broker.fills)

        if pos is None or key in self._reported:
            return None
        if error:
            r = self._result(pos)
            r.status, r.reason = "error", error
            self._reported.add(key)
            return r
        if pos.status in ("closed", "skipped", "stopped"):
            self._reported.add(key)
            return self._result(pos)
        return None                                       # still open (positional) or no entry today

    # ----------------------------------------------------------------- results
    def _result(self, pos: Position) -> DayResult:
        key = pos.date
        fills = self._fills.get(key, [])
        r = DayResult(date=dt.date.fromisoformat(key), status=pos.status, fills=fills)
        if not pos.legs:
            r.reason = pos.note
            return r
        reasons = []
        for l in pos.legs:
            if l.exit_reason and l.exit_reason not in reasons:
                reasons.append(l.exit_reason)
        r.reason = " | ".join(reasons) or pos.note
        main = [l for l in pos.legs if l.role == "main"]
        r.expiry = dt.date.fromisoformat(pos.legs[0].expiry)
        r.strike = main[0].strike if main else pos.legs[0].strike
        r.credit = round(pos.net_credit_rs(), 2)
        r.gross = round(pos.mtm_rs(), 2)
        rates = getattr(self.cfg, "BACKTEST_CHARGES", None)
        r.charges = round(sum(fill_charges(f["side"], f["price"], f["qty"], rates) for f in fills), 2)
        r.net = round(r.gross - r.charges, 2)
        if fills:
            multi = fills[0]["time"].date() != fills[-1]["time"].date()
            fmt = "%m-%d %H:%M" if multi else "%H:%M"
            r.entry_time = fills[0]["time"].strftime(fmt)
            r.exit_time = fills[-1]["time"].strftime(fmt) if pos.status != "open" else ""
            try:
                r.spot_entry = round(self.src.spot(self.underlying, fills[0]["time"].date())
                                     .close_asof(fills[0]["time"]), 2)
            except (BacktestAbort, TypeError):
                pass
        r.legs = [{"label": l.label, "side": l.side, "role": l.role, "qty": l.qty,
                   "entry": l.entry_price, "exit": l.exit_price, "reason": l.exit_reason} for l in pos.legs]
        lo, hi = self._mtm.get(key, [0.0, 0.0])
        r.worst_mtm, r.best_mtm = round(lo, 2), round(hi, 2)
        return r

    def _track_mtm(self, key, day, pos, fills_today):
        """Worst / best open MTM minute by minute while the position was open today."""
        all_fills = self._fills.get(key, [])
        if not all_fills:
            return
        entry_t = all_fills[0]["time"]
        start = max(entry_t, dt.datetime.combine(day, dt.time(9, 15)))
        exit_at = {}
        for l in pos.legs:
            for f in all_fills:
                if f["contract"] == l.label and f["side"] != l.side:
                    exit_at[l.id] = f["time"]
        end = dt.datetime.combine(day, dt.time(15, 30))
        if not pos.open_legs() and exit_at:
            end = min(end, max(exit_at.values()))
        if end <= start:
            return
        series = {l.id: self.src.option(l.contract, day) for l in pos.legs}
        lo, hi = self._mtm.get(key, [0.0, 0.0])
        t = start + dt.timedelta(minutes=1)
        while t <= end:
            mtm = 0.0
            for l in pos.legs:
                if l.id in exit_at and t >= exit_at[l.id]:
                    px = l.exit_price
                else:
                    px = series[l.id].close_asof(t)
                    if px is None:
                        continue
                sign = 1 if l.side == "sell" else -1
                mtm += sign * (l.entry_price - px) * l.qty
            lo, hi = min(lo, mtm), max(hi, mtm)
            t += dt.timedelta(minutes=1)
        self._mtm[key] = [lo, hi]
