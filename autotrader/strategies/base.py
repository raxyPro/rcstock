from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field

from broker import Broker, Contract


@dataclass
class LegPlan:
    contract: Contract
    side: str        # "buy" | "sell"
    qty: int
    role: str        # "main" | "hedge"


@dataclass
class ExitSignal:
    leg_ids: list[str]           # empty list = all open legs
    reason: str
    detail: dict = field(default_factory=dict)


def hhmm(s: str) -> dt.time:
    h, m = str(s).split(":")
    return dt.time(int(h), int(m))


class Strategy:
    """Intraday/positional option strategy run by core.engine.Engine.

    Timing hooks have defaults driven by settings.py (ENTRY_TIME, EXIT_TIME, LATE_ENTRY_MINUTES),
    which is how the original short_straddle works; strategy-file strategies override them."""
    name = "base"

    def position_key(self, day: dt.date) -> dt.date:
        """Which position a trading day belongs to (the day itself, or e.g. the week's Monday)."""
        return day

    def entry_window(self, day: dt.date, tz):
        """(entry time, latest entry time) for this day, or None if no entry is scheduled today."""
        e = dt.datetime.combine(day, hhmm(self.cfg.ENTRY_TIME), tzinfo=tz)
        late = e + dt.timedelta(minutes=self.cfg.LATE_ENTRY_MINUTES)
        return e, min(late, dt.datetime.combine(day, hhmm(self.cfg.EXIT_TIME), tzinfo=tz))

    def session_end(self, day: dt.date, tz) -> dt.datetime:
        """Stop the day's loop here; an open positional trade is carried to the next session."""
        return dt.datetime.combine(day, dt.time(15, 30), tzinfo=tz)

    def exit_time_for(self, day: dt.date, tz) -> dt.datetime:
        return dt.datetime.combine(day, hhmm(self.cfg.EXIT_TIME), tzinfo=tz)

    def plan_entry(self, broker: Broker, now: dt.datetime) -> list[LegPlan]:
        raise NotImplementedError

    def check_exit(self, position: "Position", now: dt.datetime) -> ExitSignal | None:  # noqa: F821
        raise NotImplementedError
