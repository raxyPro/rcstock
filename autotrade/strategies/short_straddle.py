"""
Sell ATM CE + ATM PE (weekly expiry), optionally with bought wings.
Exits:
  * time:  at EXIT_TIME, close everything
  * stop:  SL_MODE="combined" -> total MTM loss >= SL_PCT% of net credit -> close all
           SL_MODE="per_leg"  -> a short leg's LTP >= entry * (1 + SL_PCT/100) -> close that leg
"""
from __future__ import annotations

import datetime as dt
import logging

from broker import Broker, BrokerError, Contract

from .base import ExitSignal, LegPlan, Strategy

log = logging.getLogger("straddle")


def hhmm(s: str) -> dt.time:
    h, m = s.split(":")
    return dt.time(int(h), int(m))


class ShortStraddle(Strategy):
    name = "nifty_short_straddle"

    def __init__(self, cfg):
        self.cfg = cfg
        self.exit_time = hhmm(cfg.EXIT_TIME)

    # ------------------------------------------------------------ entry
    def pick_expiry(self, broker: Broker, today: dt.date) -> dt.date:
        c = self.cfg
        if c.EXPIRY_OVERRIDE:
            return dt.date.fromisoformat(c.EXPIRY_OVERRIDE)
        days = (c.EXPIRY_WEEKDAY - today.weekday()) % 7
        if days == 0 and c.USE_NEXT_EXPIRY_ON_EXPIRY_DAY:
            days = 7
        target = today + dt.timedelta(days=days)
        # holiday shift: NSE moves expiry to the previous trading day
        for back in range(0, 4):
            cand = target - dt.timedelta(days=back)
            if cand < today:
                break
            if broker.expiry_exists(c.UNDERLYING, cand):
                return cand
        raise BrokerError(f"no live {c.UNDERLYING} expiry found near {target}")

    def plan_entry(self, broker: Broker, now: dt.datetime) -> list[LegPlan]:
        c = self.cfg
        expiry = self.pick_expiry(broker, now.date())
        spot = broker.spot(c.UNDERLYING)
        atm = int(round(spot / c.STRIKE_STEP) * c.STRIKE_STEP)
        qty = c.LOT_SIZE * c.LOTS
        log.info("spot %.2f -> ATM %d, expiry %s, qty %d", spot, atm, expiry, qty)

        legs = []
        if c.HEDGE_WINGS:
            legs += [
                LegPlan(Contract(c.UNDERLYING, expiry, atm + c.HEDGE_DISTANCE, "call"), "buy", qty, "hedge"),
                LegPlan(Contract(c.UNDERLYING, expiry, atm - c.HEDGE_DISTANCE, "put"), "buy", qty, "hedge"),
            ]
        legs += [
            LegPlan(Contract(c.UNDERLYING, expiry, atm, "call"), "sell", qty, "main"),
            LegPlan(Contract(c.UNDERLYING, expiry, atm, "put"), "sell", qty, "main"),
        ]
        return legs

    # ------------------------------------------------------------ exit
    def check_exit(self, pos, now: dt.datetime):
        if now.time() >= self.exit_time:
            return ExitSignal([], f"time exit {self.cfg.EXIT_TIME}")

        sl = self.cfg.SL_PCT / 100.0
        if self.cfg.SL_MODE == "combined":
            credit = pos.net_credit_rs()
            mtm = pos.mtm_rs()
            if credit > 0 and -mtm >= sl * credit:
                return ExitSignal([], f"combined SL: loss {-mtm:,.0f} >= {self.cfg.SL_PCT}% of credit {credit:,.0f}",
                                  {"mtm": mtm, "credit": credit})
        else:
            for leg in pos.open_legs():
                if leg.role == "main" and leg.side == "sell" and leg.ltp is not None \
                        and leg.ltp >= leg.entry_price * (1 + sl):
                    return ExitSignal([leg.id], f"leg SL {leg.label}: {leg.ltp:.2f} >= "
                                                f"{leg.entry_price:.2f} +{self.cfg.SL_PCT}%")
        return None
