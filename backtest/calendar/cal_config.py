"""
Settings for the Nifty calendar-spread backtester (rcstock\\backtest\\calendar).

Every value here can be overridden from the command line:
    python run_calendar.py --set MIN_SCORE=0.4 --set TARGET_PCT=50

The trade: SELL the current-month option, BUY the same strike in month+2
(next-to-next monthly expiry). Calls and puts are run as separate slots.
"""
from __future__ import annotations

import dataclasses
import datetime as dt
from dataclasses import dataclass, field

# ------------------------------------------------------------------ event calendar
# Entry is skipped when one of these falls within EVENT_DAYS_BEFORE calendar days
# after the check day (and EVENT_DAYS_AFTER days before it). Add new dates as they are announced.
EVENTS = {
    # Union Budget
    "2026-02-01": "Union Budget 2026-27",
    # RBI MPC policy announcements (last day of each meeting)
    "2026-02-06": "RBI MPC policy",
    "2026-04-08": "RBI MPC policy",
    "2026-06-05": "RBI MPC policy",
    "2026-08-05": "RBI MPC policy",
    "2026-10-07": "RBI MPC policy",
    "2026-12-04": "RBI MPC policy",
    "2027-02-05": "RBI MPC policy",
    # Elections
    "2026-05-04": "State assembly election results (WB, TN, Kerala, Assam, Puducherry)",
}


@dataclass
class CalConfig:
    # -------------------------------------------------------------- data
    SYMBOL: str = "NIFTY"
    START: str = "2026-01-01"          # first day entries are checked
    END: str = ""                      # "" = last day in the data
    PRICE_FIELD: str = "settle"        # settle | close  (settle falls back to close when 0/blank)
    LOT_SIZE: int = 65                 # fallback only; the lot is read from tblfo (lot column) per day
    STRIKE_STEP: float = 0             # 0 = infer from the near-month strikes each day (Nifty: 50)
    MONTH_OFFSET: int = 2              # far leg = month+2 (next-to-next monthly expiry)

    # -------------------------------------------------------------- pricing
    RATE: float = 0.065                # r for Black-76
    IV_FORWARD: str = "own"            # own = each leg's own-expiry futures as F; near = near futures for both
    RV_DAYS: int = 20                  # realised vol: N-day log-return stdev x sqrt(252)
    IV_RANK_DAYS: int = 60             # trailing window for IV rank / percentile
    IV_RANK_MIN_OBS: int = 20          # no entries until this many days of IV history

    # -------------------------------------------------------------- strike candidates
    STRIKES_EACH_SIDE: int = 2         # ATM and +/-2 strikes (ATM from near-month futures)
    TYPES: tuple = ("CE", "PE")

    # -------------------------------------------------------------- entry filters (all must pass)
    FAR_IV_RANK_MAX: float = 50.0      # rule 2: far ATM IV rank (0-100) must be <= this (bottom half)
    FAR_IV_MEASURE: str = "rank"       # rank = (iv-min)/(max-min); percentile = % of days below
    MIN_NEAR_DTE: int = 15             # rule 4 (calendar days)
    MAX_NEAR_DTE: int = 35
    MIN_OI_NEAR: float = 5000          # rule 5 - in tblfo units (check the diagnostics in summary.txt)
    MIN_OI_FAR: float = 5000
    MIN_VOL_NEAR: float = 500
    MIN_VOL_FAR: float = 100
    MIN_DEBIT: float = 5.0             # rupees per unit; ignore near-zero / negative debits
    EVENT_DAYS_BEFORE: int = 3         # rule 6
    EVENT_DAYS_AFTER: int = 0

    # -------------------------------------------------------------- score
    # score = expected theta capture / debit  +  W_TERM*(nearIV-farIV)/farIV  +  W_RV*(nearIV-RV)/RV
    # theta capture = flat-market P&L to the planned time exit (F and IVs unchanged), after costs + slippage
    W_TERM: float = 0.5
    W_RV: float = 0.5
    MIN_SCORE: float = 0.25

    # -------------------------------------------------------------- management
    STOP_PCT: float = 35.0             # exit at -35% of debit
    TARGET_PCT: float = 45.0           # exit at +45% of debit
    TIME_EXIT_DAYS: int = 2            # close N trading days before near expiry
    MOVE_STRIKES: float = 1.5          # move exit threshold, in strikes
    # entry  = exit when near futures has moved > MOVE_STRIKES strikes from its price at entry
    # strike = exit when |near futures - strike| > MOVE_STRIKES strikes (your literal rule; note an
    #          ATM+/-2 entry is already 2 strikes away, so it would exit the next day)
    MOVE_BASIS: str = "entry"
    REENTER_AFTER_MOVE: bool = True    # a move exit may re-enter the same day if all filters pass
    SWITCH_EXTRA: float = 0.10         # replace hurdle = cost of switching (as fraction of new debit) + this
    MIN_HOLD_DAYS: int = 3             # no replacement before this many trading days in the trade
    MAX_OPEN_CE: int = 1
    MAX_OPEN_PE: int = 1
    LOTS: int = 1

    # -------------------------------------------------------------- costs (Zerodha)
    SLIPPAGE: float = 1.0              # rupees per unit per fill (sell lower / buy higher)
    # per-order rates come from trade\backtest\costs.py DEFAULT_CHARGES; override any key here
    CHARGES: dict = field(default_factory=dict)

    # -------------------------------------------------------------- events
    EVENTS: dict = field(default_factory=lambda: dict(EVENTS))

    def event_dates(self) -> list[tuple[dt.date, str]]:
        return sorted((dt.date.fromisoformat(k), v) for k, v in self.EVENTS.items())

    def max_open(self, typ: str) -> int:
        return self.MAX_OPEN_CE if typ == "CE" else self.MAX_OPEN_PE

    def apply(self, pairs: list[str]) -> "CalConfig":
        """Apply KEY=VALUE overrides (types follow the defaults)."""
        for p in pairs or []:
            k, _, v = p.partition("=")
            k = k.strip().upper()
            if not hasattr(self, k):
                raise SystemExit(f"Unknown setting {k}")
            cur = getattr(self, k)
            if isinstance(cur, bool):
                val = v.strip().lower() in ("1", "true", "yes", "y", "on")
            elif isinstance(cur, int):
                val = int(float(v))
            elif isinstance(cur, float):
                val = float(v)
            elif isinstance(cur, tuple):
                val = tuple(x.strip().upper() for x in v.split(",") if x.strip())
            else:
                val = v.strip()
            setattr(self, k, val)
        return self

    def as_dict(self) -> dict:
        d = dataclasses.asdict(self)
        d.pop("EVENTS", None)
        return d
