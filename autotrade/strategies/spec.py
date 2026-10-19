"""
Strategy files: one TOML file per strategy in strategies/defs/.

A strategy file describes WHAT to trade; backtest and autotrade both read it, so
the rules you backtest are the rules that trade. See strategies/defs/*.toml.

Time words
  "open"  = market open + 15 min  (09:30)
  "close" = market close - 15 min (15:15)
"""
from __future__ import annotations

import datetime as dt
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

MARKET_OPEN = dt.time(9, 15)
MARKET_CLOSE = dt.time(15, 30)
BUFFER_MIN = 15

# Breeze stock codes, strike steps and lot sizes. Lot sizes change - VERIFY on NSE before trading,
# or override with lot_size = ... in the strategy's [position] section.
INSTRUMENTS = {
    "NIFTY":     {"breeze": "NIFTY",  "step": 50,  "lot": 65},
    "BANKNIFTY": {"breeze": "CNXBAN", "step": 100, "lot": 30},
    "FINNIFTY":  {"breeze": "NIFFIN", "step": 50,  "lot": 60},
}

TYPES = {"short_straddle", "long_straddle", "ma_cross"}
STYLES = {"intraday", "positional"}


class SpecError(ValueError):
    pass


def _norm(s) -> str:
    return str(s).strip().lower().replace("-", "_").replace(" ", "_")


def parse_time_word(word: str, default: dt.time) -> dt.time:
    w = str(word).strip().lower()
    if w in ("", "open"):
        return (dt.datetime.combine(dt.date.today(), MARKET_OPEN) + dt.timedelta(minutes=BUFFER_MIN)).time() \
            if w == "open" else default
    if w == "close":
        return (dt.datetime.combine(dt.date.today(), MARKET_CLOSE) - dt.timedelta(minutes=BUFFER_MIN)).time()
    w = w.replace("am", "").replace("pm", "").replace(".", ":").strip()
    try:
        h, m = (w.split(":") + ["0"])[:2]
        t = dt.time(int(h), int(m))
    except ValueError:
        raise SpecError(f"bad time '{word}' - use HH:MM, 'open' or 'close'") from None
    if not (MARKET_OPEN <= t <= MARKET_CLOSE):
        raise SpecError(f"time {t:%H:%M} is outside market hours 09:15-15:30")
    return t


def parse_when(text: str, side: str) -> tuple[str, dt.time]:
    """'daily 10:00' | 'daily open' | 'weekly open' | 'daily close' | 'weekly close' | 'expiry close'
    -> (period, time). side = 'entry' or 'exit'."""
    parts = str(text).strip().lower().split()
    if not parts:
        raise SpecError(f"{side}.when is empty")
    period = parts[0]
    word = parts[1] if len(parts) > 1 else ("open" if side == "entry" else "close")
    allowed = {"entry": {"daily", "weekly"}, "exit": {"daily", "weekly", "expiry"}}[side]
    if period not in allowed:
        raise SpecError(f"{side}.when '{text}': first word must be one of {sorted(allowed)}")
    return period, parse_time_word(word, dt.time(9, 30))


@dataclass
class Spec:
    path: Path
    name: str
    description: str
    type: str
    instruments: list[str]
    style: str
    raw: dict = field(repr=False)

    # entry / exit
    entry_period: str = "daily"
    entry_time: dt.time = dt.time(9, 30)
    late_minutes: int = 30
    exit_period: str = "daily"
    exit_time: dt.time = dt.time(15, 15)
    stop_loss_pct: float = 0.0
    target_pct: float = 0.0
    sl_mode: str = "combined"
    max_loss_rs: float = 0.0

    # position
    lots: int = 1
    expiry: str = "nearest"
    hedge_distance: int = 0
    lot_size_override: int | None = None

    # signal (ma_cross)
    signal: dict = field(default_factory=dict)

    # backtest / live
    backtest: dict = field(default_factory=dict)
    live: dict = field(default_factory=dict)

    def instrument(self, name: str) -> dict:
        info = dict(INSTRUMENTS[name])
        if self.lot_size_override:
            info["lot"] = int(self.lot_size_override)
        return info

    @property
    def is_straddle(self) -> bool:
        return self.type in ("short_straddle", "long_straddle")

    def summary(self) -> str:
        lines = [f"{self.name}  [{self.type}, {self.style}]  {', '.join(self.instruments)}",
                 f"  {self.description}"]
        if self.is_straddle:
            lines.append(f"  entry {self.entry_period} {self.entry_time:%H:%M}  |  exit {self.exit_period} "
                         f"{self.exit_time:%H:%M}  |  SL {f'{self.stop_loss_pct:g}%' if self.stop_loss_pct else 'off'} "
                         f"({self.sl_mode})  |  target {f'{self.target_pct:g}%' if self.target_pct else 'off'}  |  "
                         f"lots {self.lots}  |  expiry {self.expiry}")
        else:
            s = self.signal
            lines.append(f"  {s.get('timeframe')} {s.get('ma_type', 'sma').upper()} {s.get('fast')}/{s.get('slow')}"
                         f"  short trades {'on' if s.get('allow_short') else 'off'}  |  lots {self.lots}")
        return "\n".join(lines)


def load_spec(path: str | Path, overrides: dict | None = None) -> Spec:
    """Load and validate a strategy file. overrides: {"exit.stop_loss_pct": 30, ...}"""
    path = Path(path)
    with path.open("rb") as f:
        raw = tomllib.load(f)
    for k, v in (overrides or {}).items():
        sec, _, key = k.partition(".")
        if not key:
            raise SpecError(f"override '{k}' must look like section.key")
        raw.setdefault(sec, {})[key] = v

    st = raw.get("strategy", {})
    for req in ("name", "type", "instrument", "style"):
        if req not in st:
            raise SpecError(f"{path.name}: [strategy] needs '{req}'")
    typ = _norm(st["type"])
    if typ not in TYPES:
        raise SpecError(f"type '{st['type']}' - use one of: long straddle, short straddle, ma cross")
    style = _norm(st["style"])
    if style not in STYLES:
        raise SpecError(f"style '{st['style']}' - use intraday or positional")
    inst = st["instrument"] if isinstance(st["instrument"], list) else [st["instrument"]]
    inst = [str(x).upper().replace(" ", "") for x in inst]
    for x in inst:
        if x not in INSTRUMENTS:
            raise SpecError(f"instrument '{x}' unknown - known: {', '.join(INSTRUMENTS)}")

    pos = raw.get("position", {})
    spec = Spec(path=path, name=str(st["name"]), description=str(st.get("description", "")), type=typ,
                instruments=inst, style=style, raw=raw, lots=int(pos.get("lots", 1)),
                expiry=_norm(pos.get("expiry", "nearest")), hedge_distance=int(pos.get("hedge_distance", 0)),
                lot_size_override=pos.get("lot_size"), backtest=dict(raw.get("backtest", {})),
                live=dict(raw.get("live", {})), signal=dict(raw.get("signal", {})))

    ent, ex = raw.get("entry", {}), raw.get("exit", {})
    if spec.is_straddle:
        spec.entry_period, spec.entry_time = parse_when(ent.get("when", "daily open"), "entry")
        spec.exit_period, spec.exit_time = parse_when(ex.get("when", "daily close"), "exit")
        spec.late_minutes = int(ent.get("late_minutes", 30))
        if style == "intraday" and (spec.entry_period != "daily" or spec.exit_period != "daily"):
            raise SpecError("intraday strategies must use 'daily ...' for both entry and exit")
        if style == "intraday" and spec.exit_time <= spec.entry_time:
            raise SpecError("exit time must be after entry time")
        if style == "positional" and spec.exit_period == "daily":
            raise SpecError("positional strategies exit 'weekly close' or 'expiry close', not daily")
        if spec.expiry not in ("nearest", "next", "after_exit"):
            raise SpecError("position.expiry must be nearest, next or after_exit")
    else:
        sig = spec.signal
        for req in ("timeframe", "fast", "slow"):
            if req not in sig:
                raise SpecError(f"[signal] needs '{req}' for ma_cross")
        if int(sig["fast"]) >= int(sig["slow"]):
            raise SpecError("signal.fast must be smaller than signal.slow")
    spec.stop_loss_pct = float(ex.get("stop_loss_pct", 0) or 0)
    spec.target_pct = float(ex.get("target_pct", 0) or 0)
    spec.sl_mode = _norm(ex.get("sl_mode", "combined"))
    spec.max_loss_rs = float(ex.get("max_loss_rs", 0) or 0)
    if spec.sl_mode not in ("combined", "per_leg"):
        raise SpecError("exit.sl_mode must be combined or per_leg")
    return spec
