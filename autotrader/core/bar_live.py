"""
Live / paper trading for candle strategies (e.g. ma_cross).

  * Signals come from Nifty INDEX candles - the same data the backtest uses.
  * At start it loads recent history so the averages are ready, then builds candles from
    live spot prices polled every poll_seconds.
  * When a candle completes, the strategy decides; a change of position is executed in
    the nearest-month index FUTURE (the index itself cannot be traded).
  * The position is saved in a state file and carried across days. Futures are rolled
    to the next month at 15:00 on expiry day.
  * Kill switch: create a file named STOP next to run.py -> flattens and exits.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import logging
import os
from pathlib import Path

from broker import BrokerError, Contract, OrderError
from backtest.bars import Bar, norm_tf

log = logging.getLogger("bar_live")

OPEN, CLOSE = dt.time(9, 15), dt.time(15, 30)
TF_MIN = {"5m": 5, "15m": 15, "30m": 30, "60m": 60}


def bucket_start(t: dt.datetime, tf: str) -> dt.datetime:
    if tf == "1d":
        return dt.datetime.combine(t.date(), OPEN, tzinfo=t.tzinfo)
    mins = TF_MIN[tf]
    since = (t.hour * 60 + t.minute) - (OPEN.hour * 60 + OPEN.minute)
    return dt.datetime.combine(t.date(), OPEN, tzinfo=t.tzinfo) + dt.timedelta(minutes=(since // mins) * mins)


def bar_end(start: dt.datetime, tf: str) -> dt.datetime:
    if tf == "1d":
        return dt.datetime.combine(start.date(), dt.time(15, 20), tzinfo=start.tzinfo)   # daily decided at 15:20
    return min(start + dt.timedelta(minutes=TF_MIN[tf]), dt.datetime.combine(start.date(), CLOSE, tzinfo=start.tzinfo))


class BarLiveEngine:
    def __init__(self, *, strategy, underlying: str, qty: int, timeframe: str, broker, clock, state_file: Path,
                 history=None, history_symbol: str = "NIFTY", poll_seconds: int = 10, square_off_eod: bool = False,
                 eod_time: dt.time = dt.time(15, 15), kill_file: str = "STOP", journal: Path | None = None,
                 mode: str = "paper"):
        self.s = strategy
        self.und = underlying
        self.qty = qty
        self.tf = norm_tf(timeframe)
        self.b = broker
        self.clock = clock
        self.state_file = Path(state_file)
        self.history = history
        self.hsym = history_symbol
        self.poll = poll_seconds
        self.eod = square_off_eod
        self.eod_time = eod_time
        self.kill = Path(kill_file)
        self.journal = journal or self.state_file.with_suffix(".trades.csv")
        self.mode = mode
        self.closes: list[float] = []
        self.forming: Bar | None = None
        self._fut_cache: dict[dt.date, dt.date] = {}
        self.state = self._load()

    # ------------------------------------------------------------------ state
    def _load(self) -> dict:
        if self.state_file.exists():
            st = json.loads(self.state_file.read_text())
            log.info("resuming: position %s %s", st.get("position"), st.get("contract"))
            return st
        return {"position": 0, "contract": None, "entry_price": None, "entry_time": None, "last_bar": None}

    def _save(self):
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.state_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.state, indent=2, default=str))
        os.replace(tmp, self.state_file)

    @property
    def pos(self) -> int:
        return int(self.state["position"])

    # ------------------------------------------------------------------ warm-up
    def warm_up(self):
        now = self.clock.now()
        if self.history is None:
            log.warning("no history source - strategy needs %d candles before its first signal", self.s.warmup_bars)
            return
        per_day = {"5m": 75, "15m": 25, "30m": 13, "60m": 7, "1d": 1}[self.tf]
        days = int((self.s.warmup_bars + 10) / per_day * 1.6) + 10
        bars = self.history.bars(self.hsym, self.tf, now.date() - dt.timedelta(days=days), now.date())
        cur = bucket_start(now.replace(tzinfo=None), self.tf).replace(tzinfo=None)
        done = [b for b in bars if b.t < cur]
        for b in done:
            self.closes.append(b.c)
            if len(self.closes) >= self.s.warmup_bars:
                self.s.target(self.closes, self.pos)          # keep the strategy's internal state in sync
        partial = [b for b in bars if b.t == cur]
        if partial:
            p = partial[0]
            self.forming = Bar(cur.replace(tzinfo=now.tzinfo), p.o, p.h, p.l, p.c)
        log.info("warm-up: %d completed %s candles loaded (last %s)", len(done), self.tf,
                 done[-1].t if done else "-")

    # ------------------------------------------------------------------ futures
    def future_for(self, today: dt.date) -> Contract:
        """Nearest-month future that does not expire today."""
        if today not in self._fut_cache:
            d = today + dt.timedelta(days=1)
            for _ in range(75):
                if d.weekday() < 5 and self.b.future_expiry_exists(self.und, d):
                    self._fut_cache[today] = d
                    break
                d += dt.timedelta(days=1)
            else:
                raise BrokerError(f"no {self.und} futures expiry found in the next 75 days")
        return Contract.future(self.und, self._fut_cache[today])

    # ------------------------------------------------------------------ orders
    def _trade(self, side: str, c: Contract, why: str) -> float:
        fn = self.b.buy if side == "buy" else self.b.sell
        fill = fn(c, self.qty, "macross")
        log.warning("%s %s x%d @ %.2f  (%s)", side.upper(), c.label, self.qty, fill.price, why)
        new = not self.journal.exists()
        self.journal.parent.mkdir(parents=True, exist_ok=True)
        with self.journal.open("a", newline="") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["time", "mode", "contract", "side", "qty", "price", "reason"])
            w.writerow([self.clock.now().strftime("%Y-%m-%d %H:%M:%S"), self.mode, c.label, side, self.qty,
                        fill.price, why])
        return fill.price

    def go_to(self, target: int, why: str):
        if target == self.pos:
            return
        now = self.clock.now()
        if self.pos != 0:
            held = self.state["contract"]
            c = Contract.future(held["underlying"], dt.date.fromisoformat(held["expiry"]))
            px = self._trade("sell" if self.pos > 0 else "buy", c, why)
            pts = (px - self.state["entry_price"]) * (1 if self.pos > 0 else -1)
            log.warning("closed %s: %+.2f points, Rs %+.0f before charges", "long" if self.pos > 0 else "short",
                        pts, pts * self.qty)
            self.state.update(position=0, contract=None, entry_price=None, entry_time=None)
            self._save()
        if target != 0:
            c = self.future_for(now.date())
            px = self._trade("buy" if target > 0 else "sell", c, why)
            self.state.update(position=target, contract={"underlying": c.underlying, "expiry": c.expiry.isoformat()},
                              entry_price=px, entry_time=now.isoformat())
            self._save()

    # ------------------------------------------------------------------ main loop
    def run(self):
        self.warm_up()
        log.info("live %s: %s %s, qty %d, position %d, polling every %ds", self.mode, self.s.name, self.tf,
                 self.qty, self.pos, self.poll)
        rolled_today = False
        while True:
            now = self.clock.now()
            if self.kill.exists():
                log.warning("kill switch - flattening")
                self._safe(lambda: self.go_to(0, "kill switch"))
                break
            if now.time() >= CLOSE:
                log.info("market closed - position %d carried to next session", self.pos)
                break
            if now.time() < OPEN:
                self.clock.sleep(min(60, (dt.datetime.combine(now.date(), OPEN, tzinfo=now.tzinfo) - now)
                                     .total_seconds()))
                continue
            try:
                px = self.b.spot(self.und)
            except BrokerError as e:
                log.warning("spot failed: %s", e)
                self.clock.sleep(self.poll)
                continue
            self._on_price(now, px)

            if self.eod and self.pos != 0 and now.time() >= self.eod_time:
                self._safe(lambda: self.go_to(0, "end-of-day square-off"))
            if self.pos != 0 and not rolled_today and now.time() >= dt.time(15, 0):
                held = dt.date.fromisoformat(self.state["contract"]["expiry"])
                if held <= now.date():
                    tgt = self.pos
                    log.warning("rolling %s future expiring %s", self.und, held)
                    self._safe(lambda: (self.go_to(0, "roll: close expiring future"), self.go_to(tgt, "roll: open next month")))
                    rolled_today = True
            self.clock.sleep(self.poll)

    def _on_price(self, now: dt.datetime, px: float):
        start = bucket_start(now, self.tf)
        if self.forming is None or self.forming.t != start:
            if self.forming is not None:
                self._complete(self.forming)
            self.forming = Bar(start, px, px, px, px)
        else:
            b = self.forming
            b.h, b.l, b.c = max(b.h, px), min(b.l, px), px
        if self.tf == "1d" and now >= bar_end(self.forming.t, "1d") and self.state.get("last_bar") != str(start.date()):
            self._complete(self.forming)

    def _complete(self, bar: Bar):
        key = str(bar.t.date()) if self.tf == "1d" else bar.t.isoformat()
        if self.state.get("last_bar") == key:
            return
        self.closes.append(bar.c)
        self.state["last_bar"] = key
        self._save()
        if len(self.closes) < self.s.warmup_bars:
            log.info("candle %s close %.2f (warming up %d/%d)", key, bar.c, len(self.closes), self.s.warmup_bars)
            return
        tgt, why = self.s.target(self.closes, self.pos)
        log.info("candle %s close %.2f -> target %d %s", key, bar.c, tgt, why)
        if tgt != self.pos:
            self._safe(lambda: self.go_to(tgt, why))

    def _safe(self, fn, tries: int = 5):
        for i in range(1, tries + 1):
            try:
                fn()
                return True
            except (BrokerError, OrderError) as e:
                log.error("order attempt %d failed: %s", i, e)
                self.clock.sleep(5)
        log.critical("ORDERS FAILED %d times - CHECK YOUR POSITION IN ICICI DIRECT", tries)
        return False
