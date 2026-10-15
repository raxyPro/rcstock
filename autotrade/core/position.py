"""Position model + crash-safe JSON state (one file per trading day)."""
from __future__ import annotations

import datetime as dt
import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path

from broker import Contract


@dataclass
class Leg:
    id: str
    underlying: str
    expiry: str
    strike: int
    right: str
    side: str            # side of the ENTRY order
    role: str
    qty: int
    entry_price: float
    entry_order: str
    ltp: float | None = None
    exit_price: float | None = None
    exit_order: str | None = None
    exit_reason: str | None = None

    @property
    def contract(self) -> Contract:
        return Contract(self.underlying, dt.date.fromisoformat(self.expiry), self.strike, self.right)

    @property
    def label(self) -> str:
        return self.contract.label

    @property
    def is_open(self) -> bool:
        return self.exit_price is None

    def pnl_rs(self) -> float:
        px = self.exit_price if self.exit_price is not None else self.ltp
        if px is None:
            return 0.0
        sign = 1 if self.side == "sell" else -1
        return sign * (self.entry_price - px) * self.qty


@dataclass
class Position:
    date: str
    strategy: str
    mode: str
    status: str = "idle"     # idle | entering | open | exiting | closed | skipped | stopped
    legs: list[Leg] = field(default_factory=list)
    note: str = ""
    last_quote_ok: str | None = None
    pending_exit: str | None = None

    def open_legs(self) -> list[Leg]:
        return [l for l in self.legs if l.is_open]

    def net_credit_rs(self) -> float:
        return sum((l.entry_price if l.side == "sell" else -l.entry_price) * l.qty for l in self.legs)

    def mtm_rs(self) -> float:
        return sum(l.pnl_rs() for l in self.legs)


class StateStore:
    def __init__(self, folder: str, strategy: str):
        self.dir = Path(folder)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.strategy = strategy

    def path(self, day: dt.date) -> Path:
        return self.dir / f"{day.isoformat()}_{self.strategy}.json"

    def load(self, day: dt.date) -> Position | None:
        p = self.path(day)
        if not p.exists():
            return None
        d = json.loads(p.read_text())
        d["legs"] = [Leg(**l) for l in d.get("legs", [])]
        return Position(**d)

    def save(self, pos: Position) -> None:
        p = self.path(dt.date.fromisoformat(pos.date))
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(asdict(pos), indent=2))
        os.replace(tmp, p)   # atomic: never leaves a half-written state file
