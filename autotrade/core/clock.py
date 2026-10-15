from __future__ import annotations

import datetime as dt
import time
try:
    from zoneinfo import ZoneInfo
    IST = ZoneInfo("Asia/Kolkata")
except Exception:  # Windows without the tzdata package
    IST = dt.timezone(dt.timedelta(hours=5, minutes=30), "IST")


class Clock:
    def now(self) -> dt.datetime:
        return dt.datetime.now(IST)

    def sleep(self, seconds: float) -> None:
        time.sleep(max(0.0, seconds))


class SimClock(Clock):
    """Virtual clock: sleep() advances time instantly."""

    def __init__(self, start: dt.datetime):
        self._now = start

    def now(self) -> dt.datetime:
        return self._now

    def sleep(self, seconds: float) -> None:
        self._now += dt.timedelta(seconds=max(0.0, seconds))
