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


class Strategy:
    name = "base"

    def plan_entry(self, broker: Broker, now: dt.datetime) -> list[LegPlan]:
        raise NotImplementedError

    def check_exit(self, position: "Position", now: dt.datetime) -> ExitSignal | None:  # noqa: F821
        raise NotImplementedError
