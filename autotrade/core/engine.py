"""
Trading engine: one strategy, one trade per day.

Lifecycle:  idle -> entering -> open -> exiting -> closed
Safety:
  * state saved after every fill, so a restart resumes monitoring instead of re-entering
  * entry is all-or-nothing: if any leg fails, filled legs are flattened
  * shorts are closed before hedges; exits retry and never give up silently
  * hard rupee loss cap, stale-quote exit, kill-switch file
"""
from __future__ import annotations

import csv
import datetime as dt
import logging
from pathlib import Path

from broker import Broker, BrokerError, OrderError, RateLimitError
from strategies.base import ExitSignal, Strategy

from .clock import Clock
from .position import Leg, Position, StateStore

log = logging.getLogger("engine")


def session_end_of(now: dt.datetime) -> dt.datetime:
    return dt.datetime.combine(now.date(), dt.time(15, 30), tzinfo=now.tzinfo)


class Engine:
    def __init__(self, cfg, broker: Broker, strategy: Strategy, clock: Clock, store: StateStore):
        self.cfg = cfg
        self.broker = broker
        self.strategy = strategy
        self.clock = clock
        self.store = store
        self.kill_file = Path(cfg.KILL_FILE)
        self.journal = Path(cfg.LOG_DIR) / "trades.csv"

    # ================================================================ main loop
    def run(self) -> Position:
        now = self.clock.now()
        today = now.date()
        key = self.strategy.position_key(today)
        pos = self.store.load(key)
        if pos is None:
            pos = Position(date=key.isoformat(), strategy=self.strategy.name, mode=self.cfg.MODE)
            self.store.save(pos)
        else:
            log.info("resuming %s state: status=%s, %d legs", key, pos.status, len(pos.legs))
            if pos.status == "entering":
                log.critical("restarted during entry — flattening recorded legs. "
                             "CHECK YOUR BROKER POSITIONS for any unrecorded fills.")
                self._exit(pos, ExitSignal([], "restart during entry"))
            elif pos.status == "exiting":
                pos.status = "open"   # retry the exit through the normal path
            if pos.status == "open":
                # restart the stale-quote timer so downtime before the restart isn't counted
                pos.last_quote_ok = now.isoformat()

        window = self.strategy.entry_window(today, now.tzinfo)
        session_end = self.strategy.session_end(today, now.tzinfo)

        last_wait_log = None
        while pos.status not in ("closed", "skipped", "stopped"):
            now = self.clock.now()

            if self.kill_file.exists():
                log.warning("kill switch file %s found", self.kill_file)
                if pos.open_legs():
                    self._exit(pos, ExitSignal([], "kill switch"))
                pos.status = "stopped"
                break

            if pos.status == "idle":
                if window is None:
                    log.info("no entry scheduled today (%s)", today)
                    break
                entry_t, late_t = window
                if now < entry_t:
                    if last_wait_log is None or (now - last_wait_log).total_seconds() >= 300:
                        mins = (entry_t - now).total_seconds() / 60
                        log.info("waiting for entry at %s (%.0f min to go) - leave this window open",
                                 entry_t.strftime("%H:%M"), mins)
                        last_wait_log = now
                    self.clock.sleep(min(self.cfg.POLL_SECONDS * 6, (entry_t - now).total_seconds()))
                    continue
                if now > late_t:
                    pos.status, pos.note = "skipped", f"started too late ({now:%H:%M})"
                    log.warning(pos.note)
                    break
                self._enter(pos)

            elif pos.status == "open":
                if now >= session_end and pos.open_legs() and not pos.pending_exit:
                    log.info("session over - carrying open position to the next trading day")
                    break
                try:
                    self._monitor(pos, now)
                except Exception:  # noqa: BLE001  never let one bad poll kill a live position
                    log.exception("unexpected error while monitoring - continuing")

            self.store.save(pos)
            if pos.status == "open":
                self.clock.sleep(self.cfg.POLL_SECONDS)

        self.store.save(pos)
        self._summary(pos)
        return pos

    # ================================================================ entry
    def _enter(self, pos: Position):
        try:
            plan = self.strategy.plan_entry(self.broker, self.clock.now())
        except BrokerError as e:
            pos.status, pos.note = "skipped", f"entry planning failed: {e}"
            log.error(pos.note)
            return

        pos.status = "entering"
        pos.entry_day = self.clock.now().date().isoformat()
        self.store.save(pos)
        # hedges first so shorts are never naked even for a moment
        plan.sort(key=lambda p: 0 if p.role == "hedge" else 1)
        for p in plan:
            try:
                fn = self.broker.sell if p.side == "sell" else self.broker.buy
                fill = fn(p.contract, p.qty, f"{self.strategy.name[:8]}E")
            except (BrokerError, OrderError) as e:
                log.error("entry leg %s failed: %s — unwinding", p.contract.label, e)
                self._exit(pos, ExitSignal([], f"entry failed: {e}"))
                if not pos.open_legs():
                    pos.status = "closed"
                    pos.note = f"entry failed: {e}"
                return
            pos.legs.append(Leg(id=f"{p.role}-{p.contract.right}-{p.contract.strike}",
                                underlying=p.contract.underlying, expiry=p.contract.expiry.isoformat(),
                                strike=p.contract.strike, right=p.contract.right, side=p.side,
                                role=p.role, qty=p.qty, entry_price=fill.price, entry_order=fill.order_id,
                                ltp=fill.price))
            self.store.save(pos)   # persist every fill immediately

        pos.status = "open"
        pos.last_quote_ok = self.clock.now().isoformat()
        now = self.clock.now()
        exit_t = min(self.strategy.exit_time_for(now.date(), now.tzinfo), session_end_of(now))
        mins = max((exit_t - now).total_seconds() / 60, 0)
        est = int(len(pos.legs) * (60 / self.cfg.POLL_SECONDS) * mins)
        budget = getattr(self.cfg, "API_CALLS_PER_DAY", 5000)
        log.info("API use estimate to %s: ~%d quote calls today (daily budget %d)", exit_t.strftime("%H:%M"), est, budget)
        if est > 0.85 * budget:
            log.warning("quote polling may exceed the daily API limit - raise POLL_SECONDS")
        nc = pos.net_credit_rs()
        log.info("ENTERED: %s | net %s Rs %.0f", ", ".join(f"{l.side} {l.label} @{l.entry_price}" for l in pos.legs),
                 "credit" if nc >= 0 else "debit", abs(nc))

    # ================================================================ monitor
    def _monitor(self, pos: Position, now: dt.datetime):
        if pos.pending_exit:
            self._exit(pos, ExitSignal([], pos.pending_exit))
            return
        ok = True
        for leg in pos.open_legs():
            try:
                leg.ltp = self.broker.option_ltp(leg.contract)
            except BrokerError as e:
                ok = False
                log.warning("quote failed %s: %s", leg.label, e)
        if ok:
            pos.last_quote_ok = now.isoformat()
        else:
            stale = (now - dt.datetime.fromisoformat(pos.last_quote_ok)).total_seconds()
            if stale >= self.cfg.STALE_QUOTE_EXIT_SECONDS:
                self._exit(pos, ExitSignal([], f"quotes stale for {stale:.0f}s"))
                return

        mtm = pos.mtm_rs()
        log.info("%s MTM Rs %.0f | %s", now.strftime("%H:%M:%S"), mtm,
                 " ".join(f"{l.label}={l.ltp}" for l in pos.open_legs()))

        if self.cfg.MAX_LOSS_RS and -mtm >= self.cfg.MAX_LOSS_RS:
            self._exit(pos, ExitSignal([], f"max loss cap Rs {self.cfg.MAX_LOSS_RS}"))
            return

        sig = self.strategy.check_exit(pos, now)
        if sig:
            self._exit(pos, sig)

        # nothing short left -> close remaining hedges too
        if pos.status == "open" and not any(l.role == "main" for l in pos.open_legs()):
            self._exit(pos, ExitSignal([], "all short legs closed"))

    # ================================================================ exit
    def _exit(self, pos: Position, sig: ExitSignal):
        targets = [l for l in pos.open_legs() if not sig.leg_ids or l.id in sig.leg_ids]
        if not targets:
            return
        log.warning("EXIT (%s): %s", sig.reason, ", ".join(l.label for l in targets))
        pos.status = "exiting"
        self.store.save(pos)
        targets.sort(key=lambda l: 0 if l.role == "main" else 1)   # shorts first

        for leg in targets:
            for attempt in range(1, self.cfg.MAX_EXIT_RETRIES + 1):
                try:
                    fn = self.broker.buy if leg.side == "sell" else self.broker.sell
                    fill = fn(leg.contract, leg.qty, f"{self.strategy.name[:8]}X")
                    leg.exit_price, leg.exit_order, leg.exit_reason = fill.price, fill.order_id, sig.reason
                    self.store.save(pos)
                    self._journal(pos, leg)
                    break
                except (BrokerError, OrderError) as e:
                    log.error("exit %s attempt %d failed: %s", leg.label, attempt, e)
                    self.clock.sleep(10 if isinstance(e, RateLimitError) else 2)
            else:
                log.critical("COULD NOT CLOSE %s after %d tries — MANUAL ACTION NEEDED. "
                             "Engine will keep retrying.", leg.label, self.cfg.MAX_EXIT_RETRIES)

        still_open = [l for l in targets if l.is_open]
        if still_open:
            pos.status = "open"
            pos.pending_exit = sig.reason          # monitor retries this every poll
        elif pos.open_legs():
            pos.status = "open"
            pos.pending_exit = None
        else:
            pos.status = "closed"
            pos.pending_exit = None
            pos.note = sig.reason
        self.store.save(pos)

    # ================================================================ reporting
    def _journal(self, pos: Position, leg: Leg):
        new = not self.journal.exists()
        self.journal.parent.mkdir(parents=True, exist_ok=True)
        with self.journal.open("a", newline="") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["date", "mode", "strategy", "leg", "side", "qty", "entry", "exit", "pnl_rs", "reason"])
            w.writerow([pos.date, pos.mode, pos.strategy, leg.label, leg.side, leg.qty,
                        leg.entry_price, leg.exit_price, round(leg.pnl_rs(), 2), leg.exit_reason])

    def _summary(self, pos: Position):
        log.info("=" * 60)
        log.info("DAY END %s [%s] status=%s note=%s", pos.date, pos.mode, pos.status, pos.note)
        for l in pos.legs:
            log.info("  %-28s %s %d @ %.2f -> %s  P&L Rs %.0f", l.label, l.side, l.qty, l.entry_price,
                     l.exit_price, l.pnl_rs())
        if pos.legs:
            log.info("  NET P&L Rs %.0f on credit Rs %.0f", pos.mtm_rs(), pos.net_credit_rs())
        log.info("=" * 60)
