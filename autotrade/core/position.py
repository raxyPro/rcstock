"""Position model + crash-safe JSON state (one file per trading day)."""
from __future__ import annotations

import datetime as dt
import json
import logging
import os
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

from broker import Contract

log = logging.getLogger("state")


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
    entry_day: str | None = None      # trading day the position was opened (positional trades span days)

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
        """Never raises: a failed state save must not crash a live trading loop.
        Dropbox/OneDrive/antivirus can lock the file for a moment, so retry, then fall
        back to a direct write, then a backup file, and log loudly if all fail."""
        p = self.path(dt.date.fromisoformat(pos.date))
        data = json.dumps(asdict(pos), indent=2)
        tmp = p.with_suffix(".tmp")
        for attempt in range(5):          # ~1.5 s worst case
            try:
                tmp.write_text(data)
                os.replace(tmp, p)   # atomic: never leaves a half-written state file
                return
            except OSError:
                time.sleep(0.1 * (attempt + 1))
        try:
            p.write_text(data)
            log.warning("state saved with direct write (atomic replace kept failing): %s", p)
            return
        except OSError as e:
            err = e
        try:
            backup = p.with_name(p.stem + f"_backup_{int(time.time())}.json")
            backup.write_text(data)
            log.critical("could not write %s (%s) - state saved to %s instead", p, err, backup)
        except OSError as e2:
            log.critical("STATE NOT SAVED (%s / %s). Trading continues; restart safety is "
                         "reduced. Position: %s", err, e2, data)
