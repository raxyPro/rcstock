"""
DEALER (database mode) - your trading assistant. It runs on its own, picks up the trades and commands
you set in the trader app (table td_trade in the rcstock database), and writes back what it did.

    python dealer/dbdealer.py                 paper: real ICICI quotes, simulated fills (default)
    python dealer/dbdealer.py --mode live     real orders (asks you to type LIVE, or pass --yes)
    python dealer/dbdealer.py --mode sim      no broker at all: made-up prices, any time of day (testing)
    python dealer/dbdealer.py --once          one cycle, then stop
    python dealer/dbdealer.py --interval 10   seconds between cycles (the trader can change it too)

Commands per trade (set in the trader):
    new     nothing to do
    verify  check symbol, expiry, lot size, quantity and the latest quote; the result goes into the
            execution JSON and the trade becomes 'verified' (or 'invalid' with the reasons)
    enter   place the orders (bought legs first; verifies again if the last verify is older than 15 min);
            all legs filled -> 'in_position'. If a leg fails, the filled legs are closed again -> 'failed'
    exit    close every open leg (sold legs are bought back first) -> 'closed' with the P&L
    stop    while entering: cancel the working orders, keep what filled ('in_position' with that, or back
            to 'verified' if nothing filled)

It also reads your open positions and holdings at ICICI and Dhan for the trader's Broker positions panel;
Close there makes a one-leg closing trade ('flat', live dealer only) that ends 'closed'.

While in position it keeps the open P&L up to date and applies the trade's own exits:
close-eod squares off at 15:15, sl- / tgt- close the trade on the combined P&L.
Stop it with Ctrl+C or the trader's Stop button; on restart it carries on from the database.
"""
from __future__ import annotations

import argparse
import datetime as dt
import logging
import math
import os
import random
import sys
import re
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

from tdef.db import DB, mask, setting  # noqa: E402
from tdef import ic as icx  # noqa: E402  (ICICI through rcstock\\libs: profile, today's session)
from tdef.parser import leg_label  # noqa: E402

log = logging.getLogger("dealer")

DEALER_ID = "main"
OPEN_T, CLOSE_T = dt.time(9, 15), dt.time(15, 30)
SQUARE_OFF_T = dt.time(15, 15)          # close-eod trades
LIMIT_CANCEL_T = dt.time(15, 25)        # unfilled limit orders are cancelled here
FILL_TIMEOUT = 30                       # seconds before a "market" order is re-priced
MAX_ATTEMPTS = 4                        # placements per leg for market orders
BUFFER_PCT = 0.5                        # market = limit this % through the LTP
VERIFY_MAX_AGE = 15 * 60                # enter re-verifies when the last verify is older than this
MTM_EVERY = 60                          # seconds between P&L updates for trades without sl/tgt
TICK = 0.05
INDEX_LOTS = {"NIFTY": 65, "BANKNIFTY": 30, "FINNIFTY": 60, "MIDCPNIFTY": 120, "NIFTYNXT50": 25}
IC_CODES = {"NIFTY": "NIFTY", "BANKNIFTY": "CNXBAN", "FINNIFTY": "NIFFIN", "MIDCPNIFTY": "NIFSEL"}
IC_NAMES = {v: k for k, v in IC_CODES.items()}
POS_EVERY_OPEN, POS_EVERY_SHUT = 60, 600  # seconds between broker position reads (market open / shut)


def num(v, default=0.0) -> float:
    try:
        f = float(str(v).replace(",", "").strip())
    except (TypeError, ValueError):
        return default
    return default if f != f else f                          # NaN (an empty cell in a DataFrame)


def any_date(v) -> str | None:
    """'29-Dec-2026', '29-Dec-26', '2026-12-29', '2026-12-29T06:00:00.000Z' -> '2026-12-29'."""
    t = str(v or "").strip()
    m = re.match(r"(\d{4}-\d{2}-\d{2})", t)
    if m:
        return m.group(1)
    m = re.match(r"(\d{1,2})-([A-Za-z]{3})-(\d{2}|\d{4})\b", t)
    if m:
        try:
            return dt.datetime.strptime("-".join(m.groups()), "%d-%b-%Y" if len(m.group(3)) == 4 else "%d-%b-%y").date().isoformat()
        except ValueError:
            return None
    return None


def ts(t: dt.datetime | None = None) -> str:
    return (t or dt.datetime.now()).strftime("%Y-%m-%d %H:%M:%S")


def parse_ts(s) -> dt.datetime | None:
    try:
        return dt.datetime.strptime(str(s)[:19], "%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError):
        return None


def tick_for(segment: str, price: float) -> float:
    """A tick that is always valid: F&O 0.05 (index futures 0.10); cash by NSE's price bands, rounded up to
    a coarser step where unsure - a multiple of the real tick is always accepted."""
    if segment == "option":
        return 0.05
    if segment == "future":
        return 0.10
    for limit, step in ((1000, 0.05), (5000, 0.10), (10000, 0.50), (20000, 1.00)):
        if price < limit:
            return step
    return 5.00


def tick_round(px: float, up: bool, tick: float = TICK) -> float:
    n = px / tick
    return round((math.ceil(n - 1e-9) if up else math.floor(n + 1e-9)) * tick, 2)


def market_open(now: dt.datetime) -> bool:
    return now.weekday() < 5 and OPEN_T <= now.time() <= CLOSE_T


def cancel(acct, ins, order_id):
    """Dhan cancels by order id only; ICICI and paper take the instrument too."""
    if hasattr(acct, "contract"):
        acct.cancel(order_id)
    else:
        acct.cancel(ins, order_id)


class LegError(Exception):
    """A problem with one leg (bad contract, no quote ...)."""


class BrokerDown(LegError):
    """The broker's server did not answer properly (HTTP 5xx, blank / non-JSON reply, timeout).
    Says nothing about the trade itself, so it never makes a trade invalid."""


TRANSIENT_WORDS = ("http 5", "expecting value", "no http response", "no response", "timed out", "timeout",
                   "connection", "temporarily", "unavailable", "bad gateway", "gateway", "empty body")


def is_transient(text: str) -> bool:
    t = str(text).lower()
    return any(w in t for w in TRANSIENT_WORDS) and not is_auth_error(t)


# ============================================================================ market access
class Instr:
    """One leg's contract, in the shape the ICICI code wants."""

    def __init__(self, leg: dict, ic_code: str):
        self.leg = leg
        self.symbol = leg["symbol"]
        self.code = ic_code
        self.segment = leg["segment"]
        self.exchange = "NSE" if self.segment == "equity" else "NFO"
        self.expiry = dt.date.fromisoformat(leg["expiry"]) if leg.get("expiry") else None
        self.strike = leg.get("strike") or 0
        self.right = leg.get("right") if self.segment == "option" else ("others" if self.segment == "future" else "")
        self.label = leg_label(leg)

    @property
    def key(self):
        return (self.code, self.segment, str(self.expiry or ""), self.strike, self.right)

    def breeze_args(self) -> dict:
        if self.segment == "equity":
            return {"expiry_date": "", "right": "", "strike_price": ""}
        return {"expiry_date": f"{self.expiry.isoformat()}T06:00:00.000Z", "right": self.right,
                "strike_price": str(int(self.strike) if float(self.strike).is_integer() else self.strike)}

    def ic_product(self, close: str) -> str:
        if self.leg.get("product"):                 # closing a position: same product as the position
            return str(self.leg["product"]).lower()
        if self.segment == "equity":
            return "margin" if close == "eod" else "cash"
        return "options" if self.segment == "option" else "futures"


AUTH_WORDS = ("session", "expired", "invalid user", "customer details", "unauthor", "authenticat",
              "not logged", "login", "api key", "checksum")


def is_auth_error(text: str) -> bool:
    t = text.lower()
    return any(w in t for w in AUTH_WORDS)


def quiet_sdk():
    """The Breeze SDK sets its own loggers to DEBUG when imported and logs every reply - funds with the
    bank account, quotes, orders - into the dealer's console and log. Keep only its warnings and errors."""
    for name in ("APILogger", "WebsocketLogger"):
        logging.getLogger(name).setLevel(logging.WARNING)


class IcMarket:
    """ICICI Direct through the shared library (rcstock\\libs\\srvBreeze): quotes for every account, orders for
    ac-ic. The library does the session, the Breeze calls, error handling and the allow_trading switch; this adds
    what trading needs: spacing between calls, retries on ICICI server errors, and fills / positions in the
    dealer's shape. A reply saying the session is no longer valid marks it dead; the dealer then logs in again."""

    GAP = 0.65                     # seconds between calls: keeps under ICICI's 100 calls / minute;
                                   # back-to-back quotes also get HTTP 503
    TRIES = 4                      # a server error is tried again after 1, 2 and 4 seconds

    def __init__(self, sb):
        self.sb = sb               # srvBreeze.SrvBreeze(profile)
        self._codes: dict[str, str] = {}
        self.dead = ""
        self._last_call = 0.0

    def _call(self, what: str, name: str, raw: bool = False, **params):
        """One library call, spaced from the previous one, retried on a server error (never on a real answer).
        Returns what SrvBreeze.call returns; raises BrokerDown, or the library's BreezeError for a real refusal."""
        from srvBreeze import BreezeSessionError
        last = ""
        for i in range(self.TRIES):
            wait = self._last_call + self.GAP - time.time()
            if wait > 0:
                time.sleep(wait)
            try:
                return self.sb.call(name, raw=raw, **params)
            except BreezeSessionError as e:                    # nobody logged in today
                self.dead = str(e)[:160]
                raise LegError(str(e)) from None
            except Exception as e:  # noqa: BLE001
                text = str(e)
                if is_auth_error(text) and "no data" not in text.lower():
                    self.dead = text[:160]
                if not is_transient(text):
                    raise
                last = text
            finally:
                self._last_call = time.time()
            if i < self.TRIES - 1:
                time.sleep(2 ** i)
        m = re.search(r"HTTP (\d{3})", last)
        raise BrokerDown(f"ICICI server not responding{' (HTTP ' + m.group(1) + ')' if m else ''} on {what} "
                         f"after {self.TRIES} tries - nothing wrong with the trade, try again shortly")

    def code_for(self, symbol: str) -> str:
        if symbol in IC_CODES:
            return IC_CODES[symbol]
        if symbol not in self._codes:
            try:
                # raw: get_names answers without the usual Status / Success wrapper
                r = self._call(f"stock code {symbol}", "names", raw=True, exchange_code="NSE", stock_code=symbol)
                code = (r or {}).get("isec_stock_code") if isinstance(r, dict) else None
            except (BrokerDown, LegError):
                raise
            except Exception:  # noqa: BLE001
                code = None
            if not code:
                raise LegError(f"ICICI has no stock code for {symbol}")
            self._codes[symbol] = code
        return self._codes[symbol]

    @staticmethod
    def _rows(r) -> list[dict]:
        if r is None:
            return []
        if hasattr(r, "to_dict"):                                # DataFrame from the library
            return r.to_dict("records") if len(r) else []
        if isinstance(r, dict):
            return [r]
        return list(r)

    def quote(self, ins: Instr) -> dict:
        prod = "cash" if ins.segment == "equity" else ("options" if ins.segment == "option" else "futures")
        try:
            rows = self._rows(self._call(f"quote {ins.label}", "quotes", stock_code=ins.code, exchange_code=ins.exchange,
                                         product_type=prod, **ins.breeze_args()))
        except (BrokerDown, LegError):
            raise
        except Exception as e:  # noqa: BLE001  (BreezeError: ICICI's answer)
            raise LegError(f"no quote for {ins.label}: {e} - check the expiry / strike") from None
        if not rows:
            raise LegError(f"no quote for {ins.label}: empty - check the expiry / strike")
        row = next((x for x in rows if str(x.get("exg", "")).upper() == ins.exchange), rows[0])
        f = lambda k: num(row.get(k))  # noqa: E731
        q = {"ltp": f("ltp"), "bid": f("bbp"), "ask": f("bop"), "close": f("pcls"), "at": ts(), "source": "icici"}
        if q["ltp"] <= 0:
            q["ltp"] = q["close"]
        if q["ltp"] <= 0:
            raise LegError(f"{ins.label}: quote is 0 - not traded")
        return q

    def positions(self) -> list[dict]:
        """Open positions (F&O and today's cash), one row each, quantity != 0."""
        out = []
        for x in self._rows(self._call("positions", "portfolio_positions")):
            qty = int(num(x.get("qty")))
            if not qty:
                continue
            exch = str(x.get("exg", "")).upper()
            right = str(x.get("right", "")).lower()
            ptype = str(x.get("prd", "")).lower()
            seg = "equity" if exch in ("NSE", "BSE") else ("future" if "fut" in ptype or right == "others" else "option")
            sign = -1 if str(x.get("act", "buy")).lower().startswith("s") else 1
            code = str(x.get("ic_sym", "")).upper()
            avg, ltp = num(x.get("avg")), num(x.get("ltp")) or num(x.get("prc"))
            if seg == "option":
                product = "options"
            elif seg == "future":
                product = "futures"
            else:
                product = ptype if ptype in ("margin", "cash", "mtf", "eatm") else "margin"
            out.append({"kind": "position", "icici_code": code, "symbol": IC_NAMES.get(code, code), "segment": seg,
                        "expiry": any_date(x.get("expdt")) if seg != "equity" else None,
                        "strike": num(x.get("stk")) if seg == "option" else None,
                        "right": ("call" if right.startswith("c") else "put") if seg == "option" else None,
                        "product": product, "net_qty": sign * qty, "avg": avg, "ltp": ltp or None,
                        "pnl": round((ltp - avg) * sign * qty, 2) if ltp else None})
        return out

    def holdings(self) -> list[dict]:
        """Delivery holdings on NSE."""
        out = []
        for x in self._rows(self._call("holdings", "portfolio_holdings", exchange_code="NSE", from_date="", to_date="",
                                       stock_code="", portfolio_type="")):
            qty = int(num(x.get("qty")))
            if qty <= 0:
                continue
            code = str(x.get("ic_sym", "")).upper()
            avg = num(x.get("avg"))
            ltp = num(x.get("current_market_price")) or num(x.get("ltp"))
            out.append({"kind": "holding", "icici_code": code, "symbol": code, "segment": "equity", "expiry": None,
                        "strike": None, "right": None, "product": "cash", "net_qty": qty, "avg": avg,
                        "ltp": ltp or None, "pnl": round((ltp - avg) * qty, 2) if ltp else None})
        return out

    def funds(self) -> dict:
        r = self._call("funds", "funds")
        return r if isinstance(r, dict) else {}

    def place(self, ins: Instr, action: str, qty: int, price: float, close: str, tag: str) -> str:
        try:
            r = self.sb.call("place_order", stock_code=ins.code, exchange_code=ins.exchange, product=ins.ic_product(close),
                             action=action, order_type="limit", stoploss="", quantity=str(qty), price=str(price),
                             validity="day", validity_date="", disclosed_quantity="0", user_remark="",
                             **ins.breeze_args())
        except Exception as e:  # noqa: BLE001  (BreezeError, BreezeTradingDisabled ...)
            raise LegError(f"order rejected: {e}") from None
        finally:
            self._last_call = time.time()
        oid = (r or {}).get("oid") or (r or {}).get("order_id") if isinstance(r, dict) else None
        if not oid:
            raise LegError(f"order rejected: no order id in {r}")
        return str(oid)

    def order(self, ins: Instr, order_id: str) -> tuple[str, float | None, int, str]:
        try:
            rows = self._rows(self._call(f"order {order_id}", "order_detail", exchange_code=ins.exchange, order_id=order_id))
        except (BrokerDown, LegError):
            raise
        except Exception as e:  # noqa: BLE001
            raise LegError(f"order {order_id}: {e}") from None
        if not rows:
            raise LegError(f"order {order_id}: not found")
        o = rows[0]
        st = str(o.get("status", "")).strip().lower()
        px = o.get("avg") or o.get("prc")
        qty = num(o.get("qty"))
        pending = num(o.get("pending_quantity"))
        cancelled = num(o.get("cancelled_quantity"))
        filled = int(qty - pending - cancelled) if "execut" in st or pending or cancelled else 0
        state = "filled" if st in ("executed", "complete", "completed") else (
            "dead" if st in ("rejected", "cancelled", "canceled", "expired", "failed") else "open")
        if state == "filled":
            filled = int(qty - cancelled)
        pxf = num(px)
        return state, (pxf if pxf > 0 else None), max(0, filled), st

    def cancel(self, ins: Instr, order_id: str):
        try:
            self.sb.call("cancel_order", exchange_code=ins.exchange, order_id=order_id)
        except Exception as e:  # noqa: BLE001
            log.warning("cancel %s failed: %s", order_id, e)
        finally:
            self._last_call = time.time()


class DhanQuotes:
    """Quotes from Dhan when ICICI is not logged in (live mode only; Dhan's market-data plan needed)."""

    def __init__(self, dhan):
        self.d = dhan

    def quote(self, ins: Instr) -> dict:
        try:
            ltp = self.d.ltp(self.d.contract(ins.leg))
        except Exception as e:  # noqa: BLE001
            raise LegError(f"no quote for {ins.label} (ICICI not logged in, Dhan: {e})") from None
        return {"ltp": ltp, "bid": 0.0, "ask": 0.0, "close": ltp, "at": ts(), "source": "dhan"}


class SimQuotes:
    """Made-up prices for --mode sim: a slow random walk around a plausible start."""
    START = {"equity": 1000.0, "future": 1000.0, "option": 100.0}

    def __init__(self, seed=7):
        self.rng = random.Random(seed)
        self.px: dict[tuple, float] = {}

    def quote(self, ins: Instr) -> dict:
        k = ins.key
        if k not in self.px:
            base = self.START[ins.segment]
            if ins.symbol in INDEX_LOTS and ins.segment == "future":
                base = 25000.0
            self.px[k] = base * self.rng.uniform(0.9, 1.1)
        self.px[k] = max(0.05, self.px[k] * math.exp(self.rng.gauss(0, 0.002)))
        p = round(self.px[k], 2)
        return {"ltp": p, "bid": round(p - 0.05, 2), "ask": round(p + 0.05, 2), "close": p, "at": ts(), "source": "sim"}


class PaperExec:
    """Simulated orders (paper and sim modes). Stateless: a limit order fills once the LTP reaches it,
    so the dealer can be restarted at any time."""

    def __init__(self, quotes):
        self.q = quotes

    def place(self, ins, action, qty, price, close, tag) -> str:
        return f"P{dt.datetime.now():%H%M%S%f}"[:16]

    def order_task(self, ins, task) -> tuple[str, float | None, int, str]:
        ltp = self.q.quote(ins)["ltp"]
        px = float(task["price_sent"])
        if (task["action"] == "buy" and ltp <= px) or (task["action"] == "sell" and ltp >= px):
            return "filled", ltp, int(task["qty_sent"]), "paper fill"
        return "open", None, 0, f"paper: waiting, LTP {ltp}"

    def cancel(self, ins, order_id):
        pass


# ============================================================================ the dealer
class DbDealer:
    def __init__(self, db: DB, mode: str, interval: int = 10, anytime: bool = False):
        self.db = db
        self.mode = mode
        self.interval = interval
        self.anytime = anytime or mode == "sim"
        self.cycle = 0
        self.started = dt.datetime.now()
        self._ic = None                 # IcMarket once logged in
        self._ic_error = ""
        self._ic_next_try = 0.0
        self._ic_resolve_at = 0.0
        self._ic_want = ""                                    # today's token in libs\\broker_session.json
        self._ic_profile = ""
        self._ic_token = ""
        self._ic_failed_token, self._ic_failed_until = "", 0.0
        self._ic_tried_token = ""
        self._ic_health_at, self._ic_health_day = 0.0, None
        self._dhan = None
        self._dhan_error = ""
        self._dhan_next_try = 0.0
        self._pos_at = 0.0
        self._sim = SimQuotes() if mode == "sim" else None
        self._paper = None
        self._instr: dict[tuple, Instr] = {}
        self._lots: dict[str, int | None] = {}
        self._last_mtm: dict[str, float] = {}
        self.stop_requested = False

    # -------------------------------------------------------------- brokers
    def ic(self) -> IcMarket | None:
        """The ICICI session, through rcstock\\libs. Today's token comes from libs\\broker_session.json, written by
        libs\\login.bat or by pasting the token in the Trader. A new token is logged in at once and replaces the
        old session only if it works; a session ICICI no longer accepts is dropped and today's token tried again."""
        if self.mode == "sim":
            return None
        t = time.time()
        if t >= self._ic_resolve_at:                       # look for a newer login at most every 15 s
            self._ic_resolve_at = t + 15
            try:
                self._ic_profile = icx.profile()
                self._ic_want = icx.session_token()
            except Exception as e:  # noqa: BLE001  (libs missing, profile not in broker.config)
                self._ic_want = ""
                self._ic_error = str(e)[:300]
                return self._ic
            w = self._ic_want
            if w and w != self._ic_token and w != self._ic_tried_token:
                self._ic_next_try = 0                      # a login not tried yet: try it now
        if self._ic is not None and self._ic.dead:
            self.drop_ic(f"ICICI no longer accepts the session ({self._ic.dead})")
        want, prof = self._ic_want, self._ic_profile
        if t >= self._ic_next_try and prof and (self._ic is None or (want and want != self._ic_token)):
            self._ic_next_try = t + 60
            if not want:
                self._ic_error = (f"no ICICI login today for {prof} - run  libs\\login.bat {prof}  or paste today's "
                                  f"token in the Trader")
            elif want == self._ic_failed_token and t < self._ic_failed_until:
                pass                                       # the same token just failed: wait for a new one
            else:
                self._ic_tried_token = want
                try:
                    import srvBreeze
                    srvBreeze.get_session(prof, refresh=True)   # a new Breeze session with today's token
                    quiet_sdk()
                    new = IcMarket(srvBreeze.SrvBreeze(prof))
                    switched = self._ic is not None
                    if switched:
                        self._instr.clear()
                    self._ic, self._ic_token = new, want
                    self._ic_error, self._ic_failed_token = "", ""
                    self._ic_health_at = t + 600
                    self.db.event(None, "dealer", "info", f"{'switched to the new' if switched else 'logged in to'} "
                                  f"ICICI session {prof} (token {mask(want)})")
                except Exception as e:  # noqa: BLE001
                    quiet_sdk()
                    why = f"ICICI login {prof} failed with token {mask(want)}: {e}"[:300]
                    self._ic_failed_token, self._ic_failed_until = want, t + 300
                    if self._ic is None:
                        self._ic_error = why
                        self.db.event(None, "dealer", "error", why + f" - run  libs\\login.bat {prof}  or paste the token in the Trader")
                    else:
                        self.db.event(None, "dealer", "warn", why + f" - still using token {mask(self._ic_token)}")
        return self._ic

    def drop_ic(self, why: str):
        self._ic = None
        self._instr.clear()
        self._ic_error = f"logging in again: {why}"
        self.db.event(None, "dealer", "info", f"ICICI: {why}")

    def ic_health(self):
        """Every 10 minutes (and at the first cycle of a new day) ask ICICI something cheap, so an
        expired session is found before a trade needs it."""
        if self._ic is None or self.mode == "sim":
            return
        today = dt.date.today()
        if time.time() < self._ic_health_at and today == self._ic_health_day:
            return
        self._ic_health_at, self._ic_health_day = time.time() + 600, today
        try:
            self._ic.funds()                               # an expired session marks itself dead in IcMarket._call
        except Exception as e:  # noqa: BLE001
            if is_auth_error(str(e)):
                self._ic.dead = str(e)[:120]

    def dhan(self):
        """Dhan session: orders only in live mode; paper and live both read your Dhan positions with it."""
        if self.mode == "sim":
            return None
        if self._dhan is None and time.time() >= self._dhan_next_try:
            try:
                from dhan_market import DhanMarket
                cid, tok = setting("DHAN_CLIENT_ID"), setting("DHAN_ACCESS_TOKEN")
                if not cid or not tok:
                    raise RuntimeError("DHAN_CLIENT_ID / DHAN_ACCESS_TOKEN not set")
                self._dhan = DhanMarket(cid, tok)
                self._dhan_error = ""
            except Exception as e:  # noqa: BLE001
                self._dhan_error = str(e)[:300]
                self._dhan_next_try = time.time() + 60
        return self._dhan

    def quotes(self):
        if self._sim:
            return self._sim
        ic = self.ic()
        if ic is None and self.mode == "live" and self.dhan() is not None:
            return DhanQuotes(self._dhan)                        # needs Dhan's market-data plan
        if ic is None:
            raise BrokerDown(f"no quotes - ICICI not connected: {self._ic_error or 'no session'}")
        return ic

    def executor(self, account: str):
        """Who places the orders: paper/sim -> PaperExec, live -> the account's broker."""
        if self.mode in ("sim", "paper"):
            if self._paper is None:
                self._paper = PaperExec(self.quotes())
            self._paper.q = self.quotes()
            return self._paper
        if account == "dhan":
            d = self.dhan()
            if d is None:
                raise LegError(f"Dhan not available: {self._dhan_error}")
            return d
        ic = self.ic()
        if ic is None:
            raise LegError(f"ICICI not available: {self._ic_error}")
        return ic

    def broker_state(self) -> dict:
        if self.mode == "sim":
            return {"ic": "sim - no broker", "dhan": "sim - no broker"}
        trading = "" if not self._ic else ("" if self._ic.sb.allow_trading else " · trading OFF in broker.config")
        out = {"ic": f"connected · {self._ic_profile} · token {mask(self._ic_token)}{trading}" if self._ic
               else (self._ic_error or "not connected yet")}
        out["dhan"] = ("connected" if self._dhan else (self._dhan_error or "not used yet")) + \
            ("" if self.mode == "live" else " (positions only - paper orders simulated)")
        return out

    def instr(self, leg: dict) -> Instr:
        k = (leg["symbol"], leg["segment"], leg.get("expiry"), leg.get("strike"), leg.get("right"), leg.get("icici_code"))
        if k not in self._instr:
            if self.mode == "sim":
                code = leg["symbol"]
            elif leg.get("icici_code"):
                code = leg["icici_code"]                             # closing an ICICI position: its own code
            elif self.ic() is not None:
                code = self.ic().code_for(leg["symbol"])
            elif self.mode == "live" and self.dhan() is not None:
                code = leg["symbol"]                                 # Dhan works from the NSE symbol
            else:
                raise BrokerDown(f"no quotes - ICICI not connected: {self._ic_error or 'no session'}")
            self._instr[k] = Instr(leg, code)
        return self._instr[k]

    def lot_size(self, symbol: str) -> int | None:
        if symbol not in self._lots:
            lot = None
            try:
                with self.db.cur(commit=False) as c:
                    c.execute("SELECT lot_size FROM fno_stock WHERE symbol = %s", (symbol,))
                    r = c.fetchone()
                    lot = int(r["lot_size"]) if r and r.get("lot_size") else None
            except Exception:  # noqa: BLE001  (table may not exist)
                lot = None
            self._lots[symbol] = lot or INDEX_LOTS.get(symbol)
        return self._lots[symbol]

    # -------------------------------------------------------------- the loop
    def run(self, once: bool = False):
        self.db.set_control("stop", 0)
        self.db.beat(DEALER_ID, pid=os.getpid(), host=self.db.host(), mode=self.mode, interval_s=self.interval,
                     started_at=self.started, stopped_at=None, phase="starting", cycle=0, message="starting",
                     brokers=self.broker_state())
        self.db.event(None, "dealer", "info", f"dealer started ({self.mode} mode, every {self.interval}s, pid {os.getpid()})")
        try:
            while True:
                ctl = self.db.control()
                if ctl.get("stop") == "1":
                    break
                try:
                    self.interval = max(3, int(ctl.get("interval") or self.interval))
                except ValueError:
                    pass
                self.one_cycle(paused=ctl.get("pause") == "1")
                if once:
                    break
                self._sleep()
        except KeyboardInterrupt:
            print("\nstopped (Ctrl+C)")
        finally:
            self.db.beat(DEALER_ID, stopped_at=dt.datetime.now(), phase="stopped", message="stopped",
                         brokers=self.broker_state())
            self.db.event(None, "dealer", "info", "dealer stopped")

    def _sleep(self):
        """Sleep the interval, but wake early for a new command or a wake/stop from the trader."""
        end = time.time() + self.interval
        while time.time() < end:
            time.sleep(min(2, max(0.2, end - time.time())))
            try:
                ctl = self.db.control()
                if ctl.get("stop") == "1":
                    return
                if ctl.get("wake") == "1":
                    self.db.set_control("wake", 0)
                    self._ic_resolve_at = 0          # e.g. a token was just pasted: look at once
                    return
                if ctl.get("pos_refresh") == "1":
                    return
                with self.db.cur(commit=False) as c:
                    c.execute("SELECT 1 FROM td_trade WHERE command_status = 'pending' LIMIT 1")
                    if c.fetchone():
                        return
            except Exception:  # noqa: BLE001
                pass

    def phase(self, now: dt.datetime) -> str:
        if self.anytime:
            return "trading (sim)"
        if now.weekday() >= 5:
            return "weekend"
        if now.time() < OPEN_T:
            return "pre-open"
        if now.time() <= CLOSE_T:
            return "trading"
        return "closed"

    def one_cycle(self, paused: bool = False):
        self.cycle += 1
        now = dt.datetime.now()
        phase = self.phase(now)
        msg = ""
        try:
            if self.mode != "sim":
                self.ic()                                   # pick up a new token / re-login before any work
                self.ic_health()
            rows = self.db.work()
            for row in rows:
                try:
                    self.process(row, now, paused)
                except Exception as e:  # noqa: BLE001  - one bad trade must not stop the others
                    log.error("%s: %s\n%s", row["tcode"], e, traceback.format_exc())
                    self.db.event(row["tcode"], "dealer", "error", f"{type(e).__name__}: {e}")
                    self.db.dealer_save(row["tcode"], message=f"dealer error: {e}")
            try:
                self.positions_sync(now)
            except Exception as e:  # noqa: BLE001
                log.error("positions: %s", e)
            active = sum(1 for r in rows if r["state"] in ("entering", "in_position", "exiting"))
            msg = f"{len(rows)} trade(s) to watch, {active} active" + (" - PAUSED (no new commands)" if paused else "")
        except Exception as e:  # noqa: BLE001
            msg = f"cycle error: {e}"
            log.error(msg)
        self.db.beat(DEALER_ID, pid=os.getpid(), mode=self.mode, interval_s=self.interval, phase="paused" if paused else phase,
                     cycle=self.cycle, message=msg[:500], brokers=self.broker_state(), stopped_at=None)
        log.info("cycle %d %s | %s", self.cycle, phase, msg)

    # -------------------------------------------------------------- broker positions (for the trader)
    def positions_sync(self, now: dt.datetime, force: bool = False):
        """Read open positions and holdings from ICICI and Dhan into td_snapshot (pos_icici, pos_dhan).
        Every minute while the market is open, every 10 minutes otherwise, and at once when the trader asks."""
        asked = self.db.control().get("pos_refresh") == "1"
        every = POS_EVERY_OPEN if market_open(now) else POS_EVERY_SHUT
        if not (force or asked or time.time() - self._pos_at >= every):
            return
        self._pos_at = time.time()
        if asked:
            self.db.set_control("pos_refresh", 0)
        for name, read in (("pos_icici", self._read_icici), ("pos_dhan", self._read_dhan)):
            snap = {"at": ts(), "mode": self.mode, "ok": False, "error": "", "rows": []}
            try:
                snap["rows"] = read()
                snap["ok"] = True
            except Exception as e:  # noqa: BLE001
                snap["error"] = str(e)[:300]
            self.db.save_snapshot(name, snap)

    def _rows(self, broker: str, rows: list[dict]) -> list[dict]:
        out = []
        for r in rows:
            seg = r["segment"]
            label_leg = {"symbol": r["symbol"], "segment": seg, "expiry": r.get("expiry"),
                         "strike": r.get("strike"), "right": r.get("right")}
            try:
                label = leg_label(label_leg)
            except Exception:  # noqa: BLE001
                label = r.get("trading_symbol") or r["symbol"]
            ident = r.get("icici_code") if broker == "ic" else r.get("security_id")
            pid = "|".join(str(x or "") for x in (broker, r["kind"], ident, seg, r.get("expiry"), r.get("strike"),
                                                  r.get("right"), r.get("product")))
            out.append({**r, "id": pid, "broker": broker, "label": label,
                        "side": "long" if r["net_qty"] > 0 else "short", "qty": abs(int(r["net_qty"]))})
        return out

    def _read_icici(self) -> list[dict]:
        if self.mode == "sim":
            raise RuntimeError("the dealer runs in sim mode - start a paper or live dealer to read ICICI")
        ic = self.ic()
        if ic is None:
            raise RuntimeError(f"ICICI not connected: {self._ic_error or 'no session'}")
        return self._rows("ic", ic.positions() + ic.holdings())

    def _read_dhan(self) -> list[dict]:
        if self.mode == "sim":
            raise RuntimeError("the dealer runs in sim mode - start a paper or live dealer to read Dhan")
        dh = self.dhan()
        if dh is None:
            raise RuntimeError(f"Dhan not connected: {self._dhan_error or 'no session'}")
        return self._rows("dhan", dh.positions() + dh.holdings())

    # -------------------------------------------------------------- stop an entry
    def _last_look(self, acct, ins: Instr, L: dict):
        """After cancelling an entry order, read it once more: a fill that came in before the cancel counts."""
        t = L.get("task") or {}
        if isinstance(acct, PaperExec) or not t.get("order_id"):
            return
        try:
            st, avg, filled, text = acct.order(t["order_id"]) if hasattr(acct, "contract") else acct.order(ins, t["order_id"])
        except Exception as e:  # noqa: BLE001
            t["last_error"] = str(e)[:200]
            return
        new_fill = max(0, filled - t.get("counted", 0))
        if new_fill:
            px = avg or t["price_sent"]
            L["avg"] = round(((L["avg"] or 0) * L["filled"] + px * new_fill) / (L["filled"] + new_fill), 4)
            L["filled"] += new_fill
            t["counted"] = filled
        t["broker_status"] = text

    def do_stop(self, row: dict, d: dict, ex: dict):
        """Stop an entry: cancel its working orders and keep what is already filled.
        Nothing filled -> back to verified (or draft). Something filled -> in_position with just that."""
        tc = row["tcode"]
        en = ex.get("entry") or {}
        flat = bool(d.get("flat"))
        if row["state"] != "entering" or not en.get("legs"):
            self.db.dealer_save(tc, command_status="done", message="entry stopped before any order was placed")
            self.db.event(tc, "dealer", "command", "entry stopped - no order had been placed")
            return
        if en.get("unwinding"):
            self.db.dealer_save(tc, command="enter", command_status="working",
                                message="cannot stop: the failed entry is being unwound (closing the filled legs)")
            return
        acct = self.executor(d["account"])
        for x in en["legs"]:
            t = x.get("task")
            if t and t.get("status") == "open" and t.get("order_id"):
                ins = self.instr(next(y for y in d["legs"] if y["leg"] == x["leg"]))
                cancel(acct, ins, t["order_id"])
                t["status"] = "cancelled"
                self._last_look(acct, ins, x)
                self.db.event(tc, "dealer", "order", f"leg {x['leg']} order {t['order_id']} cancelled (stop)")
        en["stopped_at"] = ts()
        filled = [x for x in en["legs"] if x["filled"] > 0]
        detail = ", ".join(f"leg {x['leg']} {x['filled']}/{x['qty']}" for x in en["legs"])
        if not filled:
            state = "failed" if flat else ("verified" if (ex.get("verify") or {}).get("ok") else "draft")
            msg = "stopped - orders cancelled, nothing was filled"
            self.db.dealer_save(tc, execution=ex, state=state, command_status="done", message=msg)
            self.db.event(tc, "dealer", "exit", msg)
            return
        if flat:
            self._flat_done(tc, d, ex, en, f"partly closed (stopped): {detail}")
            return
        en["done_at"] = ts()
        ex["position"] = {"entered_at": en["done_at"], "stopped": True, "legs": [
            {"leg": x["leg"], "label": x["label"], "side": x["side"], "qty": x["filled"], "avg": x["avg"]} for x in filled]}
        ex["position"]["entry_net"] = round(sum((-1 if x["side"] == "buy" else 1) * x["avg"] * x["filled"] for x in filled), 2)
        msg = f"entry stopped - in position with what filled ({detail}); Exit closes it"
        self.db.dealer_save(tc, execution=ex, state="in_position", command_status="done", message=msg, pnl=0)
        self.db.event(tc, "dealer", "fill", msg, ex["position"])

    def _flat_done(self, tc: str, d: dict, ex: dict, en: dict, msg: str):
        """A closing trade (made by Close in the trader's broker positions) is finished: no position of its own."""
        src = d.get("source") or {}
        pnl = None
        if src.get("avg"):
            pnl = round(sum((x["avg"] - src["avg"]) * x["filled"] * (1 if x["side"] == "sell" else -1)
                            for x in en["legs"] if x["filled"]), 2)
        fills = ", ".join(f"{x['side'].upper()} {x['filled']} {x['label']} @ {x['avg']}" for x in en["legs"] if x["filled"])
        full = f"{msg}: {fills}" + (f" - P&L vs the position's average ₹{pnl:,.0f}" if pnl is not None else "")
        en["done_at"] = ts()
        self.db.dealer_save(tc, execution=ex, state="closed", command_status="done", message=full[:500], pnl=pnl)
        self.db.event(tc, "dealer", "exit", full)
        self._pos_at = 0                                         # show the broker's new positions soon

    # -------------------------------------------------------------- per trade
    def process(self, row: dict, now: dt.datetime, paused: bool):
        tc = row["tcode"]
        d = row["definition"]
        ex = row["execution"] or {}
        state, cmd, cst = row["state"], row["command"], row["command_status"]

        # closing a real broker position is only ever done by a live dealer
        if d.get("live_only") and self.mode != "live" and state not in ("closed", "failed"):
            if cst == "pending" and self.db.claim(tc, cmd):
                msg = (f"not done: this closes a real {'ICICI' if d['account'] == 'ic' else 'Dhan'} position and needs a "
                       f"LIVE dealer (this one is {self.mode}) - start a live dealer, then send Enter again")
                self.db.dealer_save(tc, state="failed" if state != "entering" else None, command_status="failed", message=msg)
                self.db.event(tc, "dealer", "warn", msg)
            return

        # a position entered by a different kind of dealer is not touched (paper vs live)
        if state in ("entering", "in_position", "exiting") and row.get("mode") and not self.same_world(row["mode"]):
            note = f"entered by a {row['mode']} dealer - this dealer runs {self.mode}; run a {row['mode']} dealer to manage it"
            if row.get("message") != note:
                self.db.dealer_save(tc, message=note)
                self.db.event(tc, "dealer", "warn", note)
            return

        if cst == "pending":
            if paused and cmd not in ("exit", "stop"):
                return                                          # paused: only exits go through
            if not self.db.claim(tc, cmd):
                return
            self.db.event(tc, "dealer", "command", f"picked up {cmd}")
            cst = "working"
            if cmd == "verify":
                self.do_verify(row, d, ex)
                return
            if cmd == "enter":
                self.start_enter(row, d, ex, now)
                return
            if cmd == "exit":
                self.start_exit(row, d, ex, reason="exit command")
                return
            if cmd == "stop":
                self.do_stop(row, d, ex)
                return
            self.db.dealer_save(tc, command_status="done", message="nothing to do")
            return

        if cmd == "enter" and cst == "working" and state not in ("entering",):
            self.start_enter(row, d, ex, now)                    # was waiting for the market to open
        elif state == "entering":
            self.progress_enter(row, d, ex, now)
        elif state == "exiting" and cst == "working":
            self.progress_exit(row, d, ex, now)
        elif state == "in_position":
            self.monitor(row, d, ex, now)

    def same_world(self, entered_mode: str) -> bool:
        live = lambda m: m == "live"  # noqa: E731
        return live(entered_mode) == live(self.mode)

    # -------------------------------------------------------------- verify
    def verify_legs(self, d: dict) -> dict:
        res = {"at": ts(), "mode": self.mode, "account": d["account"], "ok": True, "legs": [], "problems": [],
               "warnings": [], "net_value": 0.0, "gross_value": 0.0}
        for L in d["legs"]:
            v = {"leg": L["leg"], "label": leg_label(L), "side": L["side"], "problems": [], "warnings": [], "checks": []}
            res["legs"].append(v)
            try:
                ins = self.instr(L)
                v["icici_code"] = ins.code
                q = self.quotes().quote(ins)
                v["quote"] = q
                v["checks"].append(f"quote {q['ltp']} (bid {q['bid']} / ask {q['ask']})")
            except BrokerDown as e:
                v["problems"].append(str(e))
                res["broker_down"] = str(e)
                continue
            except Exception as e:  # noqa: BLE001
                v["problems"].append(str(e))
                continue
            ltp = q["ltp"]
            price = L["price"] if L["order"] == "limit" else ltp
            v["price_used"] = price
            if L["order"] == "limit":
                dev = (L["price"] / ltp - 1) * 100 if ltp else 0
                if abs(dev) > 20:
                    v["warnings"].append(f"limit {L['price']} is {dev:+.0f}% from the LTP {ltp}")
                marketable = (L["side"] == "buy" and L["price"] >= ltp) or (L["side"] == "sell" and L["price"] <= ltp)
                v["checks"].append("limit is at or through the LTP - fills at once" if marketable
                                   else "limit away from the LTP - waits for the price")
            # quantity
            if L["segment"] == "equity":
                lot = 1
                qty = L.get("qty") or (math.floor(L["amount"] / price) if L.get("amount") and price else 0)
                if L.get("amount"):
                    v["checks"].append(f"amt {L['amount']:,.0f} / price {price} = {qty} shares")
            elif d.get("flat"):                                # closing a broker position: its exact quantity
                lot, qty = None, int(L["qty"])
                v["checks"].append(f"closing {qty} of the broker position")
            else:
                lot = self.lot_size(L["symbol"])
                if d["account"] == "dhan" and self.mode == "live":
                    try:
                        c = self.dhan().contract(L) if self.dhan() else None
                        if c:
                            v["dhan_security_id"] = c["security_id"]
                            lot = c.get("lot") or lot
                    except Exception as e:  # noqa: BLE001
                        v["problems"].append(str(e))
                if not lot:
                    v["problems"].append(f"lot size of {L['symbol']} unknown (not in fno_stock) - give qty-<n>")
                    lot = 0
                if L.get("lots"):
                    qty = L["lots"] * lot
                elif L.get("qty"):
                    qty = L["qty"]
                    if lot and qty % lot:
                        v["problems"].append(f"qty {qty} is not a multiple of the lot size {lot}")
                else:
                    lots = math.floor(L["amount"] / (price * lot)) if lot and price else 0
                    qty = lots * lot
                    v["checks"].append(f"amt {L['amount']:,.0f} / ({price} x lot {lot}) = {lots} lot(s)")
                v["lot_size"] = lot
                v["lots"] = (qty // lot) if lot else None
            v["qty"] = int(qty)
            if qty <= 0:
                v["problems"].append("quantity works out to 0")
            if d["account"] == "dhan" and L["segment"] == "equity" and self.mode == "live":
                try:
                    c = self.dhan().contract(L) if self.dhan() else None
                    if c:
                        v["dhan_security_id"] = c["security_id"]
                except Exception as e:  # noqa: BLE001
                    v["problems"].append(str(e))
            v["value"] = round(qty * price, 2)
            sign = -1 if L["side"] == "buy" else 1             # buys pay, sells receive
            res["net_value"] += sign * v["value"]
            res["gross_value"] += v["value"]
        if self.mode == "live" and d["account"] == "ic" and self._ic is not None and not self._ic.sb.allow_trading:
            res["problems"].append(f"trading is switched off for ICICI profile {self._ic_profile} "
                                   f"(allow_trading in libs\\broker.config)")
        for v in res["legs"]:
            res["problems"] += [f"leg {v['leg']}: {p}" for p in v["problems"]]
            res["warnings"] += [f"leg {v['leg']}: {w}" for w in v["warnings"]]
        res["ok"] = not res["problems"]
        res["net_value"] = round(res["net_value"], 2)
        res["gross_value"] = round(res["gross_value"], 2)
        return res

    def do_verify(self, row: dict, d: dict, ex: dict):
        tc = row["tcode"]
        v = self.verify_legs(d)
        if not v["ok"] and v.get("broker_down"):
            # the broker is down, not the trade: keep its state and the last good verify
            msg = "not checked: " + v["broker_down"].replace("try again shortly", "send Verify again shortly")
            if "send Verify again" not in msg:
                msg += " - send Verify again once it is connected"
            self.db.dealer_save(tc, command_status="failed", message=msg)
            self.db.event(tc, "dealer", "warn", msg, v)
            return
        ex["verify"] = v
        ex["verify_rev"] = row["def_rev"]
        net = v["net_value"]
        if v["ok"]:
            msg = f"verified: {'pay' if net < 0 else 'receive'} ₹{abs(net):,.0f} at current prices"
            if v["warnings"]:
                msg += f" ({len(v['warnings'])} warning(s))"
        else:
            msg = "invalid: " + "; ".join(v["problems"])
        saved = self.db.dealer_save(tc, def_rev=row["def_rev"], execution=ex, state="verified" if v["ok"] else "invalid",
                                    command_status="done" if v["ok"] else "failed", message=msg)
        if not saved:
            self.db.dealer_save(tc, command_status="failed", message="definition changed during verify - send verify again")
        self.db.event(tc, "dealer", "verify", msg, v)

    # -------------------------------------------------------------- enter
    def start_enter(self, row: dict, d: dict, ex: dict, now: dt.datetime):
        tc = row["tcode"]
        if not self.anytime and not market_open(now):
            note = "enter: waiting for the market to open (09:15)"
            if row.get("message") != note:
                self.db.dealer_save(tc, message=note)
                self.db.event(tc, "dealer", "info", note)
            return
        v = ex.get("verify")
        age = (now - parse_ts(v["at"])).total_seconds() if v and parse_ts(v.get("at")) else 1e9
        if not v or not v.get("ok") or ex.get("verify_rev") != row["def_rev"] or age > VERIFY_MAX_AGE \
                or v.get("mode") != self.mode:
            v = self.verify_legs(d)
            if not v["ok"] and v.get("broker_down"):
                note = "enter: waiting for ICICI (" + v["broker_down"][:120] + ") - trying again next cycle"
                if row.get("message") != note:
                    self.db.dealer_save(tc, message=note)
                    self.db.event(tc, "dealer", "warn", note + " (" + "; ".join(v["problems"])[:200] + ")")
                return                                         # command stays 'working': retried next cycle
            ex["verify"], ex["verify_rev"] = v, row["def_rev"]
            self.db.event(tc, "dealer", "verify", "verified again before entry" if v["ok"] else
                          "verify before entry failed: " + "; ".join(v["problems"]), v)
            if not v["ok"]:
                self.db.dealer_save(tc, execution=ex, state="invalid", command_status="failed",
                                    message="not entered - " + "; ".join(v["problems"]))
                return
        legs = []
        for L, vl in zip(d["legs"], v["legs"]):
            legs.append({"leg": L["leg"], "label": vl["label"], "side": L["side"], "qty": vl["qty"],
                         "kind": L["order"], "limit": L["price"] if L["order"] == "limit" else None,
                         "dhan_security_id": vl.get("dhan_security_id"), "task": None, "filled": 0, "avg": None})
        ex["entry"] = {"started_at": ts(), "mode": self.mode, "account": d["account"], "legs": legs, "group": "buy"}
        ex.pop("exit", None)
        ex.pop("position", None)
        self.db.dealer_save(tc, execution=ex, state="entering", mode=self.mode, message="entering: placing orders")
        self.db.event(tc, "dealer", "order", f"entry started ({self.mode}) - bought legs first")
        row = {**row, "state": "entering", "mode": self.mode}
        self.progress_enter(row, d, ex, now)

    def _group(self, legs: list[dict], first: str) -> list[dict]:
        """Order of work: legs with side == first go first; the others once those are filled."""
        a = [x for x in legs if x["side"] == first]
        b = [x for x in legs if x["side"] != first]
        if a and not all(x["filled"] >= x["qty"] for x in a):
            return a
        return b if b else a

    def progress_enter(self, row: dict, d: dict, ex: dict, now: dt.datetime):
        tc = row["tcode"]
        en = ex.get("entry") or {}
        if not en.get("legs"):
            self.db.dealer_save(tc, state="failed", command_status="failed", message="entry data missing")
            return
        # an exit sent while entering: stop the entry and close what is filled
        if row["command"] == "exit":
            if row["command_status"] == "pending" and not self.db.claim(tc, "exit"):
                return
            self.start_exit(row, d, ex, reason="exit sent during entry")
            return
        if en.get("unwinding"):
            self.progress_exit(row, d, ex, now, unwind=True)
            return
        acct = self.executor(d["account"])
        work = self._group(en["legs"], "buy")
        failed = None
        for L in work:
            if L["filled"] >= L["qty"]:
                continue
            ins = self.instr(next(x for x in d["legs"] if x["leg"] == L["leg"]))
            self.step_task(tc, L, ins, acct, d["close"], now, action=L["side"])
            if L["task"] and L["task"]["status"] == "failed":
                failed = L
                break
        if failed:
            filled = [x for x in en["legs"] if x["filled"] > 0]
            en["failed_leg"], en["failed_reason"] = failed["leg"], failed["task"].get("error")
            self.db.event(tc, "dealer", "error", f"leg {failed['leg']} {failed['label']} not filled: {failed['task'].get('error')}"
                          + (" - closing the filled legs" if filled else ""))
            # cancel anything still working
            for x in en["legs"]:
                t = x.get("task")
                if t and t.get("status") == "open" and t.get("order_id"):
                    cancel(acct, self.instr(next(y for y in d["legs"] if y["leg"] == x["leg"])), t["order_id"])
                    t["status"] = "cancelled"
            if filled:
                en["unwinding"] = True
                ex["exit"] = self.exit_plan(en, reason="entry failed - unwinding")
                self.db.dealer_save(tc, execution=ex, message="entry failed - closing the filled legs")
                self.progress_exit(row, d, ex, now, unwind=True)
            else:
                self.db.dealer_save(tc, execution=ex, state="failed", command_status="failed",
                                    message=f"entry failed: leg {failed['leg']}: {failed['task'].get('error')}")
            return
        if all(x["filled"] >= x["qty"] for x in en["legs"]):
            if d.get("flat"):
                self._flat_done(tc, d, ex, en, "position closed")
                return
            en["done_at"] = ts()
            ex["position"] = {"entered_at": en["done_at"], "legs": [
                {"leg": x["leg"], "label": x["label"], "side": x["side"], "qty": x["filled"], "avg": x["avg"]} for x in en["legs"]]}
            ex["position"]["entry_net"] = round(sum((-1 if x["side"] == "buy" else 1) * x["avg"] * x["filled"]
                                                    for x in en["legs"]), 2)
            msg = f"in position: {'paid' if ex['position']['entry_net'] < 0 else 'received'} ₹{abs(ex['position']['entry_net']):,.0f}"
            self.db.dealer_save(tc, execution=ex, state="in_position", command_status="done", message=msg, pnl=0)
            self.db.event(tc, "dealer", "fill", msg, ex["position"])
            return
        waiting = [f"leg {x['leg']} {x['task']['status'] if x.get('task') else 'queued'}" for x in en["legs"] if x["filled"] < x["qty"]]
        self.db.dealer_save(tc, execution=ex, message="entering: " + ", ".join(waiting))

    # -------------------------------------------------------------- one order (entry or exit leg)
    def step_task(self, tc: str, L: dict, ins: Instr, acct, close: str, now: dt.datetime, action: str):
        """Place / check / re-price one leg. L has qty, filled, avg, kind (market|limit), limit, task."""
        t = L.get("task")
        remaining = L["qty"] - L["filled"]
        if remaining <= 0:
            return
        if t and t.get("status") in ("failed",):
            return
        if not t or t.get("status") in ("cancelled", "repriced"):
            attempt = (t or {}).get("attempt", 0) + 1
            if L["kind"] == "market" and attempt > MAX_ATTEMPTS:
                L["task"] = {**(t or {}), "status": "failed", "error": f"not filled after {MAX_ATTEMPTS} tries"}
                return
            try:
                if L["kind"] == "limit":
                    price = float(L["limit"])
                else:
                    ltp = self.quotes().quote(ins)["ltp"]
                    buf = BUFFER_PCT / 100 * attempt
                    tk = tick_for(ins.segment, ltp)
                    price = tick_round(ltp * (1 + buf), True, tk) if action == "buy" else max(tk, tick_round(ltp * (1 - buf), False, tk))
                tag = f"{tc}-{L['leg']}"
                if isinstance(acct, PaperExec) or not hasattr(acct, "contract"):
                    oid = acct.place(ins, action, remaining, price, close, tag)
                else:                                                   # Dhan
                    contract = acct.contract(ins.leg)
                    oid = acct.place(ins.leg, contract, action, remaining, price, close, tag)
            except Exception as e:  # noqa: BLE001
                L["task"] = {"attempt": attempt, "status": "failed", "error": str(e)[:300], "at": ts()}
                self.db.event(tc, "dealer", "error", f"leg {L['leg']} {action} {remaining} {ins.label}: {e}")
                return
            L["task"] = {"order_id": oid, "action": action, "qty_sent": remaining, "price_sent": price,
                         "attempt": attempt, "placed_at": ts(), "status": "open"}
            self.db.event(tc, "dealer", "order", f"leg {L['leg']} {action.upper()} {remaining} {ins.label} @ {price} "
                          f"({'limit' if L['kind'] == 'limit' else 'market as limit'}, try {attempt}) -> {oid}",
                          {"order_id": oid, "mode": self.mode})
            return
        # check the open order
        try:
            if isinstance(acct, PaperExec):
                st, avg, filled, text = acct.order_task(ins, t)
            elif hasattr(acct, "contract"):
                st, avg, filled, text = acct.order(t["order_id"])
            else:
                st, avg, filled, text = acct.order(ins, t["order_id"])
        except Exception as e:  # noqa: BLE001
            t["last_error"] = str(e)[:200]
            return
        t["broker_status"] = text
        new_fill = max(0, filled - t.get("counted", 0))
        if new_fill:
            px = avg or t["price_sent"]
            L["avg"] = round(((L["avg"] or 0) * L["filled"] + px * new_fill) / (L["filled"] + new_fill), 4)
            L["filled"] += new_fill
            t["counted"] = filled
            self.db.event(tc, "dealer", "fill", f"leg {L['leg']} {action.upper()} {new_fill} {ins.label} filled @ {px}",
                          {"order_id": t["order_id"]})
        if st == "filled" or L["filled"] >= L["qty"]:
            t["status"] = "filled"
            t["filled_at"] = ts()
            return
        if st == "dead":
            if L["kind"] == "market":
                t["status"] = "repriced"                               # placed again next cycle
                self.db.event(tc, "dealer", "warn", f"leg {L['leg']} order {t['order_id']} {text} - trying again")
            else:
                t["status"] = "failed"
                t["error"] = f"order {text}"
            return
        age = (now - parse_ts(t["placed_at"])).total_seconds() if parse_ts(t.get("placed_at")) else 0
        if L["kind"] == "market" and age > FILL_TIMEOUT:
            cancel(acct, ins, t["order_id"])
            t["status"] = "repriced"
            self.db.event(tc, "dealer", "order", f"leg {L['leg']} not filled in {FILL_TIMEOUT}s - cancelled, re-pricing")
        elif L["kind"] == "limit" and not self.anytime and now.time() >= LIMIT_CANCEL_T:
            cancel(acct, ins, t["order_id"])
            t["status"] = "failed"
            t["error"] = f"limit {t['price_sent']} not filled by {LIMIT_CANCEL_T:%H:%M}"

    # -------------------------------------------------------------- position
    def monitor(self, row: dict, d: dict, ex: dict, now: dt.datetime):
        tc = row["tcode"]
        pos = ex.get("position")
        if not pos:
            return
        has_rules = bool(d.get("sl") or d.get("target") or d.get("close") == "eod")
        if not self.anytime and not market_open(now):
            return                                                    # no quotes outside market hours
        last = self._last_mtm.get(tc, 0)
        if not has_rules and time.time() - last < MTM_EVERY:
            return
        self._last_mtm[tc] = time.time()
        mtm, ltps = 0.0, {}
        for P in pos["legs"]:
            L = next(x for x in d["legs"] if x["leg"] == P["leg"])
            q = self.quotes().quote(self.instr(L))
            ltps[str(P["leg"])] = q["ltp"]
            mtm += (1 if P["side"] == "buy" else -1) * (q["ltp"] - P["avg"]) * P["qty"]
        pos["mtm"], pos["ltp"], pos["mtm_at"] = round(mtm, 2), ltps, ts()
        base = abs(pos.get("entry_net") or 0) or sum(P["avg"] * P["qty"] for P in pos["legs"])
        reason = None
        if d.get("close") == "eod" and not self.anytime and now.time() >= SQUARE_OFF_T:
            reason = f"close-eod square-off at {SQUARE_OFF_T:%H:%M}"
        for key, label, hit in (("sl", "stop-loss", lambda lim: mtm <= -lim), ("target", "target", lambda lim: mtm >= lim)):
            lv = d.get(key)
            if lv and not reason:
                lim = lv["value"] if lv["type"] == "rs" else base * lv["value"] / 100
                pos[f"{key}_rs"] = round(lim, 2)
                if hit(lim):
                    reason = f"{label} hit: P&L ₹{mtm:,.0f} vs {'-' if key == 'sl' else ''}₹{lim:,.0f}"
        if reason:
            self.db.event(tc, "dealer", "exit", reason)
            self.db.dealer_save(tc, command="exit", command_status="working", execution=ex)
            self.start_exit({**row, "command": "exit", "command_status": "working"}, d, ex, reason=reason)
            return
        self.db.dealer_save(tc, execution=ex, pnl=mtm, message=f"in position - open P&L ₹{mtm:,.0f}")

    # -------------------------------------------------------------- exit
    @staticmethod
    def exit_plan(en: dict, reason: str) -> dict:
        legs = [{"leg": x["leg"], "label": x["label"], "side": "sell" if x["side"] == "buy" else "buy",
                 "entry_side": x["side"], "entry_avg": x["avg"], "qty": x["filled"], "kind": "market", "limit": None,
                 "task": None, "filled": 0, "avg": None} for x in en["legs"] if x["filled"] > 0]
        return {"started_at": ts(), "reason": reason, "legs": legs}

    def start_exit(self, row: dict, d: dict, ex: dict, reason: str):
        tc = row["tcode"]
        if row["state"] not in ("in_position", "entering", "exiting"):
            self.db.dealer_save(tc, command_status="failed", message=f"nothing to exit ({row['state']})")
            return
        en = ex.get("entry") or {}
        acct = self.executor(d["account"])
        for x in en.get("legs", []):                                  # stop any entry order still working
            t = x.get("task")
            if t and t.get("status") == "open" and t.get("order_id"):
                ins = self.instr(next(y for y in d["legs"] if y["leg"] == x["leg"]))
                cancel(acct, ins, t["order_id"])
                t["status"] = "cancelled"
        if not any(x["filled"] > 0 for x in en.get("legs", [])):
            self.db.dealer_save(tc, execution=ex, state="failed", command_status="done",
                                message="exit: nothing was filled - entry cancelled")
            self.db.event(tc, "dealer", "exit", "entry cancelled before any fill")
            return
        if not (ex.get("exit") and ex["exit"].get("legs") and row["state"] == "exiting"):
            ex["exit"] = self.exit_plan(en, reason)
        self.db.dealer_save(tc, execution=ex, state="exiting", command_status="working", message=f"exiting: {reason}")
        self.db.event(tc, "dealer", "exit", f"exit started: {reason}")
        self.progress_exit({**row, "state": "exiting"}, d, ex, dt.datetime.now())

    def progress_exit(self, row: dict, d: dict, ex: dict, now: dt.datetime, unwind: bool = False):
        tc = row["tcode"]
        xt = ex.get("exit") or {}
        if not xt.get("legs"):
            self.db.dealer_save(tc, state="failed", command_status="failed", message="exit data missing")
            return
        if not self.anytime and not market_open(now):
            note = "exit: waiting for the market to open (09:15)"
            if row.get("message") != note:
                self.db.dealer_save(tc, message=note)
            return
        acct = self.executor(d["account"])
        work = self._group(xt["legs"], "buy")                         # buy back the sold legs first
        for L in work:
            if L["filled"] >= L["qty"]:
                continue
            ins = self.instr(next(x for x in d["legs"] if x["leg"] == L["leg"]))
            self.step_task(tc, L, ins, acct, d["close"], now, action=L["side"])
        bad = [x for x in xt["legs"] if x.get("task") and x["task"].get("status") == "failed"]
        if bad:
            msg = "exit FAILED for " + ", ".join(f"leg {x['leg']} ({x['task'].get('error')})" for x in bad) + \
                  " - check the broker and send Exit again"
            for x in bad:                                             # a new Exit command tries these again
                x["task"] = {**x["task"], "status": "cancelled", "attempt": 0}
            self.db.dealer_save(tc, execution=ex, state="exiting", command_status="failed", message=msg)
            self.db.event(tc, "dealer", "error", msg)
            return
        if all(x["filled"] >= x["qty"] for x in xt["legs"]):
            pnl = sum((1 if x["entry_side"] == "buy" else -1) * (x["avg"] - x["entry_avg"]) * x["qty"] for x in xt["legs"])
            xt["done_at"], xt["pnl"] = ts(), round(pnl, 2)
            if unwind:
                state, cst = "failed", "failed"
                msg = f"entry failed (leg {ex['entry'].get('failed_leg')}: {ex['entry'].get('failed_reason')}); " \
                      f"filled legs closed, P&L ₹{pnl:,.0f}"
            else:
                state, cst = "closed", "done"
                msg = f"closed ({xt.get('reason')}): P&L ₹{pnl:,.0f}"
            self.db.dealer_save(tc, execution=ex, state=state, command_status=cst, message=msg, pnl=pnl)
            self.db.event(tc, "dealer", "exit", msg, {"pnl": round(pnl, 2)})
            return
        waiting = [f"leg {x['leg']} {x['task']['status'] if x.get('task') else 'queued'}" for x in xt["legs"] if x["filled"] < x["qty"]]
        self.db.dealer_save(tc, execution=ex, message=("unwinding: " if unwind else "exiting: ") + ", ".join(waiting))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mode", choices=["sim", "paper", "live"], default=None, help="default: DEALER_MODE or paper")
    ap.add_argument("--interval", type=int, default=10, help="seconds between cycles (default 10)")
    ap.add_argument("--once", action="store_true", help="run one cycle and stop")
    ap.add_argument("--yes", action="store_true", help="live mode without the typed confirmation")
    ap.add_argument("--anytime", action="store_true", help="ignore market hours (testing)")
    ap.add_argument("--force", action="store_true", help="start even if another dealer looks alive")
    a = ap.parse_args()
    mode = a.mode or setting("DEALER_MODE", "paper").lower()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(message)s", datefmt="%H:%M:%S",
                        handlers=[logging.StreamHandler(sys.stdout),
                                  logging.FileHandler(HERE / "dbdealer.log", encoding="utf-8")])
    logging.getLogger("mysql.connector").setLevel(logging.WARNING)
    db = DB()
    st = db.dealer_status(DEALER_ID)
    if st and st.get("running") and st.get("pid") != os.getpid() and not a.force and not a.once:
        raise SystemExit(f"another dealer is running (pid {st['pid']} on {st.get('host')}, {st.get('mode')} mode, "
                         f"last beat {st['beat_age']}s ago). Stop it from the trader, or use --force.")
    if mode == "live" and not a.yes:
        print("LIVE DEALER: commands from the trader will place REAL orders (ICICI and Dhan).")
        if input("Type LIVE to continue: ").strip() != "LIVE":
            raise SystemExit("aborted")
    print(f"dealer: {mode} mode, every {a.interval}s, database {db.cfg['database']} on {db.cfg['host']}")
    DbDealer(db, mode, a.interval, anytime=a.anytime).run(once=a.once)


if __name__ == "__main__":
    main()
