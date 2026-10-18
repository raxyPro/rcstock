"""
ATM straddle (short or long), intraday or positional, driven by a strategy file.

  short: sell ATM CE + PE (optional bought wings hedge_distance points away)
  long : buy  ATM CE + PE

Exits, checked every poll:
  time     : exit.when  ('daily 14:00', 'daily close', 'weekly close', 'expiry close')
  expiry   : always out by exit time on the legs' expiry day
  stop-loss: combined -> total loss >= stop_loss_pct % of the premium (received or paid)
             per_leg  -> a main leg moves stop_loss_pct % against its entry
  target   : total profit >= target_pct % of the premium
"""
from __future__ import annotations

import datetime as dt
import logging

from broker import Broker, BrokerError, Contract

from .base import ExitSignal, LegPlan, Strategy
from .spec import MARKET_CLOSE, Spec

log = logging.getLogger("straddle")


class WeekdayCalendar:
    """Trading days = weekdays not in `holidays`. Used live; the backtester supplies one from data."""

    def __init__(self, holidays=()):
        self.holidays = {dt.date.fromisoformat(str(h)) for h in holidays}

    def is_trading_day(self, d: dt.date) -> bool:
        return d.weekday() < 5 and d not in self.holidays


def week_start(d: dt.date) -> dt.date:
    return d - dt.timedelta(days=d.weekday())


class OptionStraddle(Strategy):
    def __init__(self, spec: Spec, instrument: str, calendar=None):
        self.spec = spec
        self.inst_name = instrument
        self.inst = spec.instrument(instrument)
        self.underlying = self.inst["breeze"]
        self.side = "sell" if spec.type == "short_straddle" else "buy"
        self.name = f"{spec.name}_{instrument}".replace(" ", "_").lower()
        self.calendar = calendar or WeekdayCalendar(spec.live.get("holidays", []))
        self._nearest_cache: tuple[dt.date, dt.date] | None = None   # (searched from, expiry found)

    # ------------------------------------------------------------ calendar helpers
    def first_trading_day_of_week(self, d: dt.date) -> bool:
        return self.calendar.is_trading_day(d) and not any(
            self.calendar.is_trading_day(week_start(d) + dt.timedelta(days=i)) for i in range((d - week_start(d)).days))

    def last_trading_day_of_week(self, d: dt.date) -> bool:
        return self.calendar.is_trading_day(d) and not any(
            self.calendar.is_trading_day(d + dt.timedelta(days=i)) for i in range(1, 5 - d.weekday()))

    def planned_exit_day(self, d: dt.date) -> dt.date:
        if self.spec.exit_period == "weekly":
            x = d
            while not self.last_trading_day_of_week(x) and x.weekday() < 4:
                x += dt.timedelta(days=1)
            return x
        return d

    # ------------------------------------------------------------ engine hooks
    def position_key(self, day: dt.date) -> dt.date:
        return day if self.spec.style == "intraday" else week_start(day)

    def entry_window(self, day: dt.date, tz):
        if self.spec.entry_period == "weekly" and not self.first_trading_day_of_week(day):
            return None
        e = dt.datetime.combine(day, self.spec.entry_time, tzinfo=tz)
        late = e + dt.timedelta(minutes=self.spec.late_minutes)
        if self.spec.style == "intraday":
            late = min(late, dt.datetime.combine(day, self.spec.exit_time, tzinfo=tz))
        return e, late

    def session_end(self, day: dt.date, tz) -> dt.datetime:
        return dt.datetime.combine(day, MARKET_CLOSE, tzinfo=tz)

    def exit_time_for(self, day: dt.date, tz) -> dt.datetime:
        return dt.datetime.combine(self.planned_exit_day(day), self.spec.exit_time, tzinfo=tz)

    # ------------------------------------------------------------ entry
    def _find_expiry(self, broker: Broker, from_day: dt.date, atm: int, after: dt.date | None = None) -> dt.date:
        d = from_day if after is None else after
        for _ in range(45):
            if d.weekday() < 5 and broker.expiry_exists(self.underlying, d, atm):
                return d
            d += dt.timedelta(days=1)
        raise BrokerError(f"no {self.inst_name} option expiry found within 45 days of {from_day}")

    def pick_expiry(self, broker: Broker, today: dt.date, atm: int) -> dt.date:
        c = self._nearest_cache
        if c and c[0] <= today <= c[1]:
            nearest = c[1]
        else:
            nearest = self._find_expiry(broker, today, atm)
            self._nearest_cache = (today, nearest)
        if self.spec.expiry == "nearest":
            return nearest
        if self.spec.expiry == "next":
            return self._find_expiry(broker, today, atm, after=nearest + dt.timedelta(days=1))
        exit_day = self.planned_exit_day(today)               # after_exit
        return nearest if nearest >= exit_day else self._find_expiry(broker, today, atm, after=exit_day)

    def plan_entry(self, broker: Broker, now: dt.datetime) -> list[LegPlan]:
        spot = broker.spot(self.underlying)
        step = self.inst["step"]
        atm = int(round(spot / step) * step)
        expiry = self.pick_expiry(broker, now.date(), atm)
        qty = self.inst["lot"] * self.spec.lots
        log.info("%s spot %.2f -> ATM %d, expiry %s, qty %d (%s straddle)", self.inst_name, spot, atm, expiry,
                 qty, "short" if self.side == "sell" else "long")
        legs = []
        if self.side == "sell" and self.spec.hedge_distance:
            h = self.spec.hedge_distance
            legs += [LegPlan(Contract(self.underlying, expiry, atm + h, "call"), "buy", qty, "hedge"),
                     LegPlan(Contract(self.underlying, expiry, atm - h, "put"), "buy", qty, "hedge")]
        legs += [LegPlan(Contract(self.underlying, expiry, atm, "call"), self.side, qty, "main"),
                 LegPlan(Contract(self.underlying, expiry, atm, "put"), self.side, qty, "main")]
        return legs

    # ------------------------------------------------------------ exit
    def check_exit(self, pos, now: dt.datetime):
        sp = self.spec
        legs = pos.open_legs()
        if not legs:
            return None
        entry_day = dt.date.fromisoformat(pos.entry_day) if getattr(pos, "entry_day", None) else now.date()
        exit_at = dt.datetime.combine(self.planned_exit_day(entry_day), sp.exit_time, tzinfo=now.tzinfo)
        if now >= exit_at:
            return ExitSignal([], f"time exit {sp.exit_period} {sp.exit_time:%H:%M}")
        expiry = min(dt.date.fromisoformat(l.expiry) for l in legs)
        if now.date() >= expiry and now.time() >= sp.exit_time:
            return ExitSignal([], f"expiry day exit {expiry}")

        premium = abs(sum((l.entry_price if l.side == "sell" else -l.entry_price) * l.qty
                          for l in pos.legs if l.role == "main"))
        mtm = pos.mtm_rs()
        if sp.target_pct and premium > 0 and mtm >= sp.target_pct / 100 * premium:
            return ExitSignal([], f"target: profit {mtm:,.0f} >= {sp.target_pct:g}% of premium {premium:,.0f}")
        if sp.stop_loss_pct:
            slf = sp.stop_loss_pct / 100
            if sp.sl_mode == "combined":
                if premium > 0 and -mtm >= slf * premium:
                    return ExitSignal([], f"combined SL: loss {-mtm:,.0f} >= {sp.stop_loss_pct:g}% of premium "
                                          f"{premium:,.0f}")
            else:
                for l in legs:
                    if l.role != "main" or l.ltp is None:
                        continue
                    if (l.side == "sell" and l.ltp >= l.entry_price * (1 + slf)) or \
                            (l.side == "buy" and l.ltp <= l.entry_price * (1 - slf)):
                        return ExitSignal([l.id], f"leg SL {l.label}: {l.entry_price:.2f} -> {l.ltp:.2f} "
                                                  f"({sp.stop_loss_pct:g}%)")
        return None
