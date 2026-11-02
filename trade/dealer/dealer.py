"""
DEALER - a personal dealer that runs your trade list.

    python dealer/dealer.py                      # uses dealer/trades.toml, mode from the file
    python dealer/dealer.py --mode live          # real orders (asks you to type LIVE)
    python dealer/dealer.py --mode sim           # offline simulation, fast clock

Every cycle it:
  1. re-reads trades.toml (edit it any time)
  2. for each trade: waits for its conditions, enters, manages stop-loss / target,
     squares off intraday trades at square_off
  3. compares its book with the positions ICICI actually shows (live)
  4. writes dealer_status.json - open index.php in a browser to see it

At final_update (16:00) it does one last update, then idles without API calls. Stop it with
Ctrl+C at any time; on restart it reloads dealer_state.json and carries on.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import math
import os
import random
import sys
import time
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

from broker.base import BrokerError, RateLimitError  # noqa: E402
from core.clock import IST, Clock, SimClock  # noqa: E402

STATUS_FILE = HERE / "dealer_status.json"
STATE_FILE = HERE / "dealer_state.json"
EVENTS_FILE = HERE / "dealer_events.log"
PAUSE_FILE = HERE / "PAUSE"
FLATTEN_FILE = HERE / "FLATTEN"
OPEN_T, CLOSE_T = dt.time(9, 15), dt.time(15, 30)
TICK = 0.05

log = logging.getLogger("dealer")

ACTIVE = {"waiting", "entry_pending", "open", "exit_pending"}
FINAL = {"closed", "cancelled", "expired", "error", "closed_outside"}


# ============================================================================ helpers
def now_s(t: dt.datetime) -> str:
    return t.strftime("%Y-%m-%d %H:%M:%S")


def hhmm(s, default: dt.time) -> dt.time:
    if not s:
        return default
    h, m = str(s).split(":")[:2]
    return dt.time(int(h), int(m))


def tick_round(px: float, up: bool) -> float:
    n = px / TICK
    return round((math.ceil(n - 1e-9) if up else math.floor(n + 1e-9)) * TICK, 2)


def last_tuesday(y: int, m: int) -> dt.date:
    d = dt.date(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1)
    while d.weekday() != 1:
        d -= dt.timedelta(days=1)
    return d


def write_json(path: Path, data: dict):
    """Atomic write, tolerant of Dropbox/antivirus locks."""
    txt = json.dumps(data, indent=2, default=str)
    tmp = path.with_suffix(".tmp")
    for i in range(5):
        try:
            tmp.write_text(txt, encoding="utf-8")
            os.replace(tmp, path)
            return
        except OSError:
            time.sleep(0.1 * (i + 1))
    try:
        path.write_text(txt, encoding="utf-8")
    except OSError as e:
        log.error("could not write %s: %s", path.name, e)


# ============================================================================ trade definitions
class DefError(ValueError):
    pass


def load_defs(path: Path) -> tuple[dict, list[dict]]:
    with path.open("rb") as f:
        raw = tomllib.load(f)
    d = raw.get("dealer", {})
    trades, seen = [], set()
    for i, t in enumerate(raw.get("trade", []), 1):
        tid = str(t.get("id") or f"T{i}")
        if tid in seen:
            raise DefError(f"duplicate trade id '{tid}'")
        seen.add(tid)
        if t.get("leg"):
            trades.append(_load_multi(t, tid))
            continue
        seg = str(t.get("segment", "equity")).lower()
        if seg not in ("equity", "option", "future"):
            raise DefError(f"{tid}: segment must be equity, option or future")
        side = str(t.get("side", "")).lower()
        if side not in ("buy", "sell"):
            raise DefError(f"{tid}: side must be buy or sell")
        try:
            qty = int(t["qty"])
            assert qty > 0
        except (KeyError, ValueError, AssertionError):
            raise DefError(f"{tid}: qty must be a positive whole number") from None
        order = str(t.get("order", "market")).lower()
        if order not in ("market", "limit"):
            raise DefError(f"{tid}: order must be market or limit")
        if order == "limit" and not t.get("limit_price"):
            raise DefError(f"{tid}: limit_price is needed for a limit order")
        product = str(t.get("product", "intraday")).lower()
        if product not in ("intraday", "positional"):
            raise DefError(f"{tid}: product must be intraday or positional")
        if seg == "option":
            if str(t.get("right", "")).lower() not in ("call", "put") or not t.get("strike"):
                raise DefError(f"{tid}: options need strike and right = call/put")
        if seg in ("option", "future") and not t.get("expiry"):
            raise DefError(f"{tid}: {seg}s need expiry (a date or 'monthly')")
        for a, b, c in (("stop_loss", "sl_pct", "sl_points"), ("target", "target_pct", "target_points")):
            if sum(1 for k in (a, b, c) if t.get(k)) > 1:
                raise DefError(f"{tid}: use only one of {a} / {b} / {c}")
        trades.append({**t, "id": tid, "segment": seg, "side": side, "qty": qty, "order": order,
                       "product": product, "symbol": str(t.get("symbol", "")).upper(),
                       "right": str(t.get("right", "")).lower(), "enabled": bool(t.get("enabled", True)),
                       "ignore": bool(t.get("ignore", False))})
    return d, trades


def _load_multi(t: dict, tid: str) -> dict:
    """A trade with [[trade.leg]] blocks: all legs enter together and exit together."""
    legs = []
    for j, L in enumerate(t["leg"], 1):
        seg = str(L.get("segment", "option")).lower()
        side = str(L.get("side", "")).lower()
        if seg not in ("equity", "option", "future"):
            raise DefError(f"{tid} leg {j}: segment must be equity, option or future")
        if side not in ("buy", "sell"):
            raise DefError(f"{tid} leg {j}: side must be buy or sell")
        try:
            qty = int(L["qty"])
            assert qty > 0
        except (KeyError, ValueError, AssertionError):
            raise DefError(f"{tid} leg {j}: qty must be a positive whole number") from None
        if seg == "option" and (str(L.get("right", "")).lower() not in ("call", "put") or not L.get("strike")):
            raise DefError(f"{tid} leg {j}: options need strike and right = call/put")
        if seg != "equity" and not (L.get("expiry") or t.get("expiry")):
            raise DefError(f"{tid} leg {j}: needs expiry (on the leg or the trade)")
        legs.append({**L, "segment": seg, "side": side, "qty": qty, "right": str(L.get("right", "")).lower(),
                     "symbol": str(L.get("symbol") or t.get("symbol", "")).upper(),
                     "expiry": L.get("expiry") or t.get("expiry"),
                     "breeze_code": L.get("breeze_code") or t.get("breeze_code")})
    if not t.get("symbol") and not all(l["symbol"] for l in legs):
        raise DefError(f"{tid}: give symbol on the trade or on every leg")
    product = str(t.get("product", "intraday")).lower()
    if product not in ("intraday", "positional"):
        raise DefError(f"{tid}: product must be intraday or positional")
    for a, b in (("sl_rs", "sl_pct"), ("target_rs", "target_pct")):
        if t.get(a) and t.get(b):
            raise DefError(f"{tid}: use only one of {a} / {b}")
    for k in ("stop_loss", "sl_points", "target", "target_points"):
        if t.get(k):
            raise DefError(f"{tid}: multi-leg trades use sl_rs / sl_pct and target_rs / target_pct "
                           f"(on the combined P&L), not {k}")
    return {**t, "id": tid, "legs": legs, "segment": "multi", "side": "multi", "qty": sum(l["qty"] for l in legs),
            "order": "market", "product": product, "symbol": str(t.get("symbol") or legs[0]["symbol"]).upper(),
            "right": "", "enabled": bool(t.get("enabled", True)), "ignore": bool(t.get("ignore", False))}


def resolve_expiry(text, today: dt.date) -> dt.date:
    s = str(text).lower()
    if s in ("monthly", "current", "nearest"):
        e = last_tuesday(today.year, today.month)
        if e < today:
            nm = today.month % 12 + 1
            e = last_tuesday(today.year + (today.month == 12), nm)
        return e
    return dt.date.fromisoformat(s)


def levels(t: dict, entry: float) -> tuple[float | None, float | None]:
    """Stop-loss and target prices for a fill at `entry`."""
    sign = 1 if t["side"] == "buy" else -1
    sl = tg = None
    if t.get("stop_loss"):
        sl = float(t["stop_loss"])
    elif t.get("sl_pct"):
        sl = entry * (1 - sign * float(t["sl_pct"]) / 100)
    elif t.get("sl_points"):
        sl = entry - sign * float(t["sl_points"])
    if t.get("target"):
        tg = float(t["target"])
    elif t.get("target_pct"):
        tg = entry * (1 + sign * float(t["target_pct"]) / 100)
    elif t.get("target_points"):
        tg = entry + sign * float(t["target_points"])
    return (round(sl, 2) if sl else None), (round(tg, 2) if tg else None)


# ============================================================================ market access
class Instrument:
    def __init__(self, t: dict, code: str, today: dt.date):
        self.symbol = t["symbol"]
        self.code = code                       # Breeze stock code
        self.segment = t["segment"]
        self.exchange = "NSE" if self.segment == "equity" else "NFO"
        self.expiry = resolve_expiry(t["expiry"], today) if self.segment != "equity" else None
        self.strike = int(t.get("strike") or 0)
        self.right = t["right"] if self.segment == "option" else ("others" if self.segment == "future" else "")

    @property
    def key(self) -> tuple:
        return (self.code, self.segment, str(self.expiry or ""), self.strike, self.right)

    @property
    def label(self) -> str:
        if self.segment == "equity":
            return self.symbol
        if self.segment == "future":
            return f"{self.symbol} {self.expiry:%d%b} FUT"
        return f"{self.symbol} {self.expiry:%d%b} {self.strike} {'CE' if self.right == 'call' else 'PE'}"

    def product_for(self, product: str) -> str:
        if self.segment == "equity":
            return "margin" if product == "intraday" else "cash"
        return "options" if self.segment == "option" else "futures"

    def breeze_args(self) -> dict:
        if self.segment == "equity":
            return {"expiry_date": "", "right": "", "strike_price": ""}
        return {"expiry_date": f"{self.expiry.isoformat()}T06:00:00.000Z", "right": self.right,
                "strike_price": str(self.strike)}


class BreezeMarket:
    """Quotes, orders and positions through the existing rate-limited BreezeBroker."""

    def __init__(self, broker):
        self.bb = broker
        self.b = broker.b
        self._codes: dict[str, str] = {}

    def code_for(self, symbol: str, explicit: str | None = None) -> str:
        if explicit:
            return explicit
        if symbol not in self._codes:
            try:
                r = self.b.get_names(exchange_code="NSE", stock_code=symbol)
                code = (r or {}).get("isec_stock_code")
            except BrokerError:
                code = None
            if not code:
                raise BrokerError(f"cannot find the Breeze code for {symbol} - add breeze_code = \"...\" to the trade")
            self._codes[symbol] = code
        return self._codes[symbol]

    def ltp(self, ins: Instrument) -> float:
        prod = "cash" if ins.segment == "equity" else ("options" if ins.segment == "option" else "futures")
        r = self.b.get_quotes(stock_code=ins.code, exchange_code=ins.exchange, product_type=prod, **ins.breeze_args())
        rows = (r or {}).get("Success") or []
        if (r or {}).get("Status") != 200 or not rows:
            raise BrokerError(f"quote {ins.label}: {(r or {}).get('Error') or 'empty'}")
        row = next((x for x in rows if str(x.get("exchange_code", "")).upper() == ins.exchange), rows[0])
        return float(row["ltp"])

    def place(self, ins: Instrument, action: str, qty: int, price: float, product: str) -> str:
        r = self.b.place_order(stock_code=ins.code, exchange_code=ins.exchange, product=ins.product_for(product),
                               action=action, order_type="limit", stoploss="", quantity=str(qty), price=str(price),
                               validity="day", validity_date="", disclosed_quantity="0", user_remark="",
                               **ins.breeze_args())
        if (r or {}).get("Status") != 200 or not (r.get("Success") or {}).get("order_id"):
            raise BrokerError(f"order rejected: {(r or {}).get('Error') or r}")
        return r["Success"]["order_id"]

    def order(self, ins: Instrument, order_id: str) -> tuple[str, float | None, int]:
        r = self.b.get_order_detail(exchange_code=ins.exchange, order_id=order_id)
        rows = (r or {}).get("Success") or []
        if not rows:
            raise BrokerError(f"order {order_id}: {(r or {}).get('Error') or 'not found'}")
        o = rows[0]
        st = str(o.get("status", "")).strip().lower()
        px = o.get("average_price") or o.get("price")
        filled = o.get("executed_quantity") or o.get("filled_quantity") or (o.get("quantity") if "execut" in st else 0)
        try:
            filled = int(float(filled or 0))
        except ValueError:
            filled = 0
        return st, (float(px) if px not in (None, "", "0") else None), filled

    def cancel(self, ins: Instrument, order_id: str):
        try:
            self.b.cancel_order(exchange_code=ins.exchange, order_id=order_id)
        except BrokerError as e:
            log.warning("cancel %s failed: %s", order_id, e)

    def positions(self) -> list[dict]:
        out = []
        r = self.b.get_portfolio_positions()
        for row in (r or {}).get("Success") or []:
            out.append(_norm_position(row, "position"))
        try:
            today = dt.date.today()
            h = self.b.get_portfolio_holdings(exchange_code="NSE", from_date=f"{today - dt.timedelta(days=365)}T06:00:00.000Z",
                                              to_date=f"{today}T06:00:00.000Z", stock_code="", portfolio_type="")
            for row in (h or {}).get("Success") or []:
                out.append(_norm_position(row, "holding"))
        except BrokerError as e:
            log.info("holdings not available: %s", e)
        return [p for p in out if p["qty"]]


def _norm_position(row: dict, source: str) -> dict:
    r = {str(k).lower(): v for k, v in row.items()}

    def num(*keys):
        for k in keys:
            try:
                if r.get(k) not in (None, ""):
                    return float(r[k])
            except (TypeError, ValueError):
                pass
        return 0.0

    exch = str(r.get("exchange_code", "NSE")).upper()
    seg = "equity" if exch in ("NSE", "BSE") else ("future" if "fut" in str(r.get("product_type", "")).lower()
                                                     or str(r.get("right", "")).lower() == "others" else "option")
    qty = num("quantity", "net_quantity", "open_quantity", "available_quantity")
    if str(r.get("action", "buy")).lower().startswith("s"):
        qty = -abs(qty)
    exp = str(r.get("expiry_date") or "")[:11].strip()
    try:
        exp = dt.datetime.strptime(exp, "%d-%b-%Y").date().isoformat() if exp else ""
    except ValueError:
        exp = exp[:10]
    right = str(r.get("right", "")).lower()
    return {"source": source, "code": str(r.get("stock_code", "")).upper(), "segment": seg, "expiry": exp,
            "strike": int(num("strike_price")), "right": right if seg != "equity" else "",
            "qty": int(qty), "avg": round(num("average_price", "average_cost"), 2), "ltp": num("ltp", "current_market_price"),
            "product": r.get("product_type", "")}


class PaperMarket:
    """Real Breeze quotes, simulated fills (no orders sent)."""

    def __init__(self, real: BreezeMarket | None, quotes=None):
        self.real = real
        self.q = quotes or real
        self._orders: dict[str, dict] = {}
        self._n = 0

    def code_for(self, symbol, explicit=None):
        return self.real.code_for(symbol, explicit) if self.real else (explicit or symbol)

    def ltp(self, ins):
        return self.q.ltp(ins)

    def place(self, ins, action, qty, price, product):
        self._n += 1
        oid = f"PAPER{self._n}"
        self._orders[oid] = {"ins": ins, "action": action, "qty": qty, "price": price, "status": "ordered"}
        return oid

    def order(self, ins, order_id):
        o = self._orders[order_id]
        if o["status"] == "ordered":
            ltp = self.ltp(ins)
            if (o["action"] == "buy" and ltp <= o["price"]) or (o["action"] == "sell" and ltp >= o["price"]):
                o.update(status="executed", fill=ltp)
        return o["status"], o.get("fill"), o["qty"] if o["status"] == "executed" else 0

    def cancel(self, ins, order_id):
        self._orders[order_id]["status"] = "cancelled"

    def positions(self):
        return None                                # nothing to reconcile in paper mode


class SimQuotes:
    """Offline random-walk prices for any instrument (testing only)."""

    def __init__(self, clock, seed=1, start=None, drift=0.0):
        self.clock, self.rng, self.px, self.t = clock, random.Random(seed), {}, {}
        self.start = start or {}
        self.drift = drift

    def ltp(self, ins):
        k = ins.key
        now = self.clock.now()
        if k not in self.px:
            self.px[k] = float(self.start.get(ins.label, 100.0))
            self.t[k] = now
        mins = (now - self.t[k]).total_seconds() / 60
        for _ in range(int(mins)):
            self.px[k] = max(0.05, self.px[k] * math.exp(self.rng.gauss(self.drift, 0.003)))
        if mins >= 1:
            self.t[k] = now
        return round(self.px[k], 2)


# ============================================================================ the dealer
class Dealer:
    def __init__(self, defs_path: Path, market, clock, mode: str, overrides: dict | None = None):
        self.defs_path = defs_path
        self.m = market
        self.clock = clock
        self.mode = mode
        self.over = overrides or {}
        self.cfg: dict = {}
        self.defs: list[dict] = []
        self.def_error: str | None = None
        self.state = self._load_state()
        self.events: list[dict] = self.state.get("events", [])[-200:]
        self.broker_view = {"fetched_at": None, "positions": [], "error": None}
        self._last_reconcile = 0.0
        self._ltp: dict[tuple, tuple[float, str]] = {}
        self._instr: dict[str, Instrument] = {}
        self._missing: dict[str, int] = {}

    # ------------------------------------------------------------------ persistence
    def _load_state(self) -> dict:
        if STATE_FILE.exists():
            try:
                st = json.loads(STATE_FILE.read_text(encoding="utf-8"))
                log.info("resumed state: %d trade(s)", len(st.get("trades", {})))
                return st
            except (OSError, json.JSONDecodeError) as e:
                log.error("could not read %s (%s) - starting fresh", STATE_FILE.name, e)
        return {"trades": {}, "events": [], "final_done": None}

    def _save_state(self):
        self.state["events"] = self.events[-200:]
        write_json(STATE_FILE, self.state)

    def event(self, tid: str, msg: str, level: str = "info"):
        t = now_s(self.clock.now())
        self.events.append({"time": t, "trade": tid, "level": level, "msg": msg})
        getattr(log, "warning" if level in ("warn", "error") else "info")("[%s] %s", tid, msg)
        try:
            with EVENTS_FILE.open("a", encoding="utf-8") as f:
                f.write(f"{t}  {self.mode:<5} {tid:<6} {level:<5} {msg}\n")
        except OSError:
            pass

    # ------------------------------------------------------------------ definitions
    def reload_defs(self):
        try:
            cfg, defs = load_defs(self.defs_path)
            self.cfg = {**cfg, **self.over}
            self.defs = defs
            self.def_error = None
        except (OSError, tomllib.TOMLDecodeError, DefError) as e:
            if self.def_error != str(e):
                self.event("-", f"trades file error, keeping the previous version: {e}", "error")
            self.def_error = str(e)

    def c(self, key, default):
        return self.cfg.get(key, default)

    def instrument(self, t: dict) -> Instrument:
        cache_key = json.dumps({k: t.get(k) for k in ("symbol", "segment", "expiry", "strike", "right", "breeze_code")},
                               sort_keys=True, default=str)
        if cache_key not in self._instr:
            st = self.state["trades"].get(t["id"], {})
            if st.get("instrument"):                       # keep the contract fixed once traded
                saved = st["instrument"]
                ins = Instrument({**t, "expiry": saved.get("expiry") or t.get("expiry")}, saved["code"],
                                 self.clock.now().date())
            else:
                ins = Instrument(t, self.m.code_for(t["symbol"], t.get("breeze_code")), self.clock.now().date())
            self._instr[cache_key] = ins
        return self._instr[cache_key]

    def price(self, ins: Instrument) -> float:
        k = ins.key
        cached = self._ltp.get(k)
        if cached and cached[1] == now_s(self.clock.now())[:16]:
            return cached[0]
        px = self.m.ltp(ins)
        self._ltp[k] = (px, now_s(self.clock.now())[:16])
        return px

    # ------------------------------------------------------------------ main loop
    def run(self):
        self.reload_defs()
        if self.def_error:
            raise SystemExit(f"trades file error: {self.def_error}")
        self.event("-", f"dealer started in {self.mode} mode with {len(self.defs)} trade(s)")
        try:
            while True:
                now = self.clock.now()
                phase = self.phase(now)
                if phase == "idle":
                    self.write_status(phase, now)
                    self.clock.sleep(60)
                    if isinstance(self.clock, SimClock) and getattr(self, "stop_after_final", False):
                        break
                    continue
                self.reload_defs()
                if phase == "final":
                    self.final_update(now)
                    continue
                if phase == "trading":
                    self.cycle(now)
                self.write_status(phase, now)
                self._save_state()
                self.clock.sleep(int(self.c("poll_seconds", 20)) if phase == "trading" else 30)
        except KeyboardInterrupt:
            self.event("-", "stopped by Ctrl+C - state saved, restart to continue")
        finally:
            self._save_state()
            self.write_status("stopped", self.clock.now())

    def phase(self, now: dt.datetime) -> str:
        final_t = hhmm(self.c("final_update", "16:00"), dt.time(16, 0))
        today = now.date().isoformat()
        if now.weekday() >= 5:
            return "idle"
        if now.time() >= final_t:
            return "idle" if self.state.get("final_done") == today else "final"
        if now.time() < OPEN_T:
            return "pre_open"
        if now.time() >= CLOSE_T:
            return "post_close"
        return "trading"

    def cycle(self, now: dt.datetime):
        flatten = FLATTEN_FILE.exists()
        paused = PAUSE_FILE.exists() or flatten
        if flatten and not self.state.get("flatten_seen"):
            self.event("-", "FLATTEN file found - exiting all open trades", "warn")
            self.state["flatten_seen"] = True
        if not flatten:
            self.state.pop("flatten_seen", None)
        for t in self.defs:
            s = self.st(t["id"])
            if t["ignore"]:
                if not s.get("ignored"):
                    s["ignored"] = True
                    open_ = s["status"] in ("open", "exit_pending", "entry_pending")
                    self.event(t["id"], "ignore = true - the dealer is not touching this trade"
                               + (" (its position/order is now yours to manage)" if open_ else ""), "warn" if open_ else "info")
                continue
            if s.pop("ignored", False):
                self.event(t["id"], f"ignore removed - the dealer is managing this trade again (status {s['status']})")
            try:
                self.step(t, now, paused, flatten)
            except RateLimitError as e:
                self.event(t["id"], f"API limit: {e} - will retry", "warn")
                break
            except BrokerError as e:
                self.event(t["id"], f"broker error: {e}", "warn")
        if self.mode == "live" and time.time() - self._last_reconcile >= int(self.c("reconcile_seconds", 60)):
            self.reconcile()

    # ------------------------------------------------------------------ one trade
    def st(self, tid: str) -> dict:
        return self.state["trades"].setdefault(tid, {"status": "waiting", "first_seen": self.clock.now().date().isoformat(),
                                                     "history": []})

    def set_status(self, t, s, status, msg):
        if s["status"] != status:
            s["history"].append({"time": now_s(self.clock.now()), "from": s["status"], "to": status, "note": msg})
            s["status"] = status
        self.event(t["id"], msg)

    def step(self, t: dict, now: dt.datetime, paused: bool, flatten: bool):
        s = self.st(t["id"])
        status = s["status"]
        if status in FINAL:
            return
        if t.get("legs"):
            return self.step_multi(t, s, now, paused, flatten)
        ins = self.instrument(t)
        today = now.date().isoformat()

        if status == "waiting":
            if not t["enabled"] or paused:
                s["note"] = "disabled" if not t["enabled"] else "paused"
                return
            if t["product"] == "intraday" and s.get("first_seen") != today and not t.get("valid_till"):
                self.set_status(t, s, "expired", f"intraday trade not entered on {s['first_seen']} - expired")
                return
            if t.get("valid_till") and today > str(t["valid_till"]):
                self.set_status(t, s, "expired", f"valid_till {t['valid_till']} passed")
                return
            sq = hhmm(self.c("square_off", "15:15"), dt.time(15, 15))
            last_entry = sq if t["product"] == "intraday" else dt.time(15, 20)
            if now.time() < hhmm(t.get("start_time"), OPEN_T):
                s["note"] = f"waiting for {t.get('start_time')}"
                return
            if now.time() >= last_entry:
                s["note"] = "too late to enter today"
                return
            if t.get("adopt") and self.mode == "live" and self.try_adopt(t, s, ins):
                return
            ltp = self.price(ins)
            s["ltp"] = ltp
            if t.get("entry_above") and ltp < float(t["entry_above"]):
                s["note"] = f"waiting for LTP >= {t['entry_above']}"
                return
            if t.get("entry_below") and ltp > float(t["entry_below"]):
                s["note"] = f"waiting for LTP <= {t['entry_below']}"
                return
            self.enter(t, s, ins, ltp)
            return

        if status == "entry_pending":
            self.check_entry(t, s, ins)
            return

        if status in ("open", "exit_pending"):
            self.manage_open(t, s, ins, now, flatten)

    def entry_gate(self, t, s, now) -> bool:
        """Common 'may this trade enter now?' checks. Returns True when it may."""
        today = now.date().isoformat()
        if not t["enabled"] or PAUSE_FILE.exists() or FLATTEN_FILE.exists():
            s["note"] = "disabled" if not t["enabled"] else "paused"
            return False
        if t["product"] == "intraday" and s.get("first_seen") != today and not t.get("valid_till"):
            self.set_status(t, s, "expired", f"intraday trade not entered on {s['first_seen']} - expired")
            return False
        if t.get("valid_till") and today > str(t["valid_till"]):
            self.set_status(t, s, "expired", f"valid_till {t['valid_till']} passed")
            return False
        sq = hhmm(self.c("square_off", "15:15"), dt.time(15, 15))
        last_entry = sq if t["product"] == "intraday" else dt.time(15, 20)
        if now.time() < hhmm(t.get("start_time"), OPEN_T):
            s["note"] = f"waiting for {t.get('start_time')}"
            return False
        if now.time() >= last_entry:
            s["note"] = "too late to enter today"
            return False
        return True

    # ------------------------------------------------------------------ multi-leg trades
    def leg_ins(self, t, s, i) -> Instrument:
        L = t["legs"][i]
        ls = s["legs"][i]
        key = json.dumps([t["id"], i, {k: L.get(k) for k in ("symbol", "segment", "expiry", "strike", "right",
                                                            "breeze_code")}], default=str)
        if key not in self._instr:
            if ls.get("instrument"):
                saved = ls["instrument"]
                self._instr[key] = Instrument({**L, "expiry": saved.get("expiry") or L.get("expiry")}, saved["code"],
                                              self.clock.now().date())
            else:
                self._instr[key] = Instrument(L, self.m.code_for(L["symbol"], L.get("breeze_code")),
                                              self.clock.now().date())
        return self._instr[key]

    @staticmethod
    def _leg_pnl(L, ls, px=None) -> float:
        p = ls.get("exit_price") if ls.get("exit_price") is not None else (px if px is not None else ls.get("ltp"))
        if p is None or ls.get("entry_price") is None:
            return 0.0
        return (p - ls["entry_price"]) * L["qty"] * (1 if L["side"] == "buy" else -1)

    def _multi_levels(self, t, s):
        prem = abs(sum((-1 if L["side"] == "buy" else 1) * ls["entry_price"] * L["qty"]
                       for L, ls in zip(t["legs"], s["legs"]) if ls.get("entry_price") is not None))
        s["premium"] = round(prem, 2)
        sl = float(t["sl_rs"]) if t.get("sl_rs") else (prem * float(t["sl_pct"]) / 100 if t.get("sl_pct") else None)
        tg = float(t["target_rs"]) if t.get("target_rs") else (prem * float(t["target_pct"]) / 100
                                                               if t.get("target_pct") else None)
        return (round(sl, 2) if sl else None), (round(tg, 2) if tg else None)

    def step_multi(self, t, s, now, paused, flatten):
        n = len(t["legs"])
        if s["status"] == "waiting" and len(s.get("legs", [])) != n:
            s["legs"] = [{"status": "waiting"} for _ in range(n)]
        elif len(s.get("legs", [])) != n:
            s["note"] = "legs changed in the file after entry - the original legs are still managed"
            t = {**t, "legs": t["legs"][:len(s["legs"])]} if len(s["legs"]) <= n else t
        status = s["status"]

        if status == "waiting":
            if paused or not self.entry_gate(t, s, now):
                if paused:
                    s["note"] = "paused"
                return
            if t.get("entry_above") or t.get("entry_below"):
                trig = Instrument({"symbol": t.get("trigger_symbol", t["symbol"]), "segment": "equity", "right": ""},
                                  self.m.code_for(t.get("trigger_symbol", t["symbol"]), t.get("trigger_breeze_code")),
                                  now.date())
                spot = self.price(trig)
                s["trigger_ltp"] = spot
                if t.get("entry_above") and spot < float(t["entry_above"]):
                    s["note"] = f"waiting for {trig.label} >= {t['entry_above']} (now {spot})"
                    return
                if t.get("entry_below") and spot > float(t["entry_below"]):
                    s["note"] = f"waiting for {trig.label} <= {t['entry_below']} (now {spot})"
                    return
            self.enter_multi(t, s)
            return
        if status == "entry_pending":
            self.check_entry_multi(t, s)
            return
        if status in ("open", "exit_pending"):
            self.manage_multi(t, s, now, flatten)

    def enter_multi(self, t, s):
        order = sorted(range(len(t["legs"])), key=lambda i: 0 if t["legs"][i]["side"] == "buy" else 1)  # hedges first
        parts = []
        for i in order:
            L, ls = t["legs"][i], s["legs"][i]
            ins = self.leg_ins(t, s, i)
            try:
                ltp = self.price(ins)
                price = float(L["limit_price"]) if L.get("limit_price") else self._limit(L["side"], ltp)
                oid = self.m.place(ins, L["side"], L["qty"], price, t["product"])
            except BrokerError as e:
                ls.update(status="failed", note=str(e))
                self.event(t["id"], f"leg {i + 1} {ins.label}: order failed: {e}", "error")
                break
            ls.update(status="entry_pending", entry_order=oid, entry_order_price=price, entry_sent=now_s(self.clock.now()),
                      reprices=0, instrument={"code": ins.code, "label": ins.label, "expiry": str(ins.expiry or "")})
            parts.append(f"{L['side'].upper()} {L['qty']} {ins.label} @ {price}")
        self.set_status(t, s, "entry_pending", f"{len(t['legs'])}-leg entry: " + " | ".join(parts))

    def check_entry_multi(self, t, s):
        for i, (L, ls) in enumerate(zip(t["legs"], s["legs"])):
            if ls["status"] != "entry_pending":
                continue
            ins = self.leg_ins(t, s, i)
            stt, px, filled = self.m.order(ins, ls["entry_order"])
            if "execut" in stt:
                ls.update(status="open", entry_price=px or ls["entry_order_price"], entry_time=now_s(self.clock.now()))
                self.event(t["id"], f"leg {i + 1} FILLED {L['side']} {L['qty']} {ins.label} @ {ls['entry_price']}")
            elif any(x in stt for x in ("reject", "cancel", "expire")):
                ls.update(status="failed", note=stt)
                self.event(t["id"], f"leg {i + 1} {ins.label}: entry {stt}", "error")
            elif not L.get("limit_price"):
                age = (self.clock.now() - dt.datetime.fromisoformat(ls["entry_sent"]).replace(tzinfo=IST)).total_seconds()
                if age > int(self.c("fill_timeout", 30)):
                    self.m.cancel(ins, ls["entry_order"])
                    if ls.get("reprices", 0) >= 3:
                        ls.update(status="failed", note="not filled after 3 re-prices")
                        self.event(t["id"], f"leg {i + 1} {ins.label}: not filled after 3 re-prices", "error")
                        continue
                    price = self._limit(L["side"], self.price(ins))
                    ls.update(entry_order=self.m.place(ins, L["side"], L["qty"], price, t["product"]),
                              entry_order_price=price, entry_sent=now_s(self.clock.now()), reprices=ls.get("reprices", 0) + 1)
        states = [ls["status"] for ls in s["legs"]]
        if "failed" in states:
            for i, ls in enumerate(s["legs"]):
                if ls["status"] == "entry_pending":
                    self.m.cancel(self.leg_ins(t, s, i), ls["entry_order"])
                    ls["status"] = "cancelled"
            self.event(t["id"], "a leg failed to enter - unwinding the legs that did fill", "error")
            s["entry_failed"] = True
            if any(ls["status"] == "open" for ls in s["legs"]):
                s["status"] = "open"
                self.exit_multi(t, s, "entry failed - unwinding")
            else:
                self.set_status(t, s, "error", "multi-leg entry failed - nothing filled")
            return
        if all(x == "open" for x in states):
            s["sl_rs"], s["target_rs"] = self._multi_levels(t, s)
            s["entry_time"] = now_s(self.clock.now())
            self.set_status(t, s, "open", f"ALL {len(states)} LEGS FILLED - net premium Rs {s['premium']:,.0f}  "
                                          f"SL -Rs {s['sl_rs'] or '-'}  target +Rs {s['target_rs'] or '-'}")

    def manage_multi(self, t, s, now, flatten):
        sl, tg = self._multi_levels(t, s)
        if (sl, tg) != (s.get("sl_rs"), s.get("target_rs")):
            self.event(t["id"], f"levels updated from trades file: SL Rs {s.get('sl_rs')} -> {sl}, "
                                f"target Rs {s.get('target_rs')} -> {tg}")
            s["sl_rs"], s["target_rs"] = sl, tg
        for i, (L, ls) in enumerate(zip(t["legs"], s["legs"])):
            if ls["status"] in ("open", "exit_pending"):
                ls["ltp"] = self.price(self.leg_ins(t, s, i))
            ls["pnl"] = round(self._leg_pnl(L, ls), 2)
        s["pnl"] = round(sum(ls.get("pnl", 0) for ls in s["legs"]), 2)
        if s["status"] == "exit_pending":
            self.check_exit_multi(t, s)
            return
        mtm = s["pnl"]
        expiries = [self.leg_ins(t, s, i).expiry for i in range(len(t["legs"])) if self.leg_ins(t, s, i).expiry]
        reason = None
        if flatten:
            reason = "FLATTEN file"
        elif t.get("exit_now"):
            reason = "exit_now in trades file"
        elif s.get("sl_rs") and mtm <= -s["sl_rs"]:
            reason = f"stop-loss: loss Rs {-mtm:,.0f} >= Rs {s['sl_rs']:,.0f}"
        elif s.get("target_rs") and mtm >= s["target_rs"]:
            reason = f"target: profit Rs {mtm:,.0f} >= Rs {s['target_rs']:,.0f}"
        elif t["product"] == "intraday" and now.time() >= hhmm(self.c("square_off", "15:15"), dt.time(15, 15)):
            reason = f"intraday square-off {self.c('square_off', '15:15')}"
        elif expiries and now.date() >= min(expiries) and now.time() >= dt.time(15, 15):
            reason = f"expiry day {min(expiries)}"
        if reason:
            self.exit_multi(t, s, reason)

    def exit_multi(self, t, s, reason):
        order = sorted(range(len(t["legs"])), key=lambda i: 0 if t["legs"][i]["side"] == "sell" else 1)  # shorts first
        parts = []
        for i in order:
            L, ls = t["legs"][i], s["legs"][i]
            if ls["status"] != "open":
                continue
            ins = self.leg_ins(t, s, i)
            action = "sell" if L["side"] == "buy" else "buy"
            try:
                price = self._limit(action, self.price(ins))
                oid = self.m.place(ins, action, L["qty"], price, t["product"])
            except BrokerError as e:
                self.event(t["id"], f"leg {i + 1} exit order failed: {e} - will retry", "warn")
                continue
            ls.update(status="exit_pending", exit_order=oid, exit_order_price=price, exit_sent=now_s(self.clock.now()))
            parts.append(f"{action.upper()} {L['qty']} {ins.label} @ {price}")
        s["exit_reason"] = reason
        self.set_status(t, s, "exit_pending", f"EXIT ({reason}): " + (" | ".join(parts) or "retrying"))

    def check_exit_multi(self, t, s):
        for i, (L, ls) in enumerate(zip(t["legs"], s["legs"])):
            ins = self.leg_ins(t, s, i)
            if ls["status"] == "open":                                  # an exit order that failed to place
                action = "sell" if L["side"] == "buy" else "buy"
                try:
                    price = self._limit(action, self.price(ins))
                    ls.update(status="exit_pending", exit_order=self.m.place(ins, action, L["qty"], price, t["product"]),
                              exit_order_price=price, exit_sent=now_s(self.clock.now()))
                except BrokerError as e:
                    self.event(t["id"], f"leg {i + 1} exit retry failed: {e}", "warn")
                continue
            if ls["status"] != "exit_pending":
                continue
            stt, px, filled = self.m.order(ins, ls["exit_order"])
            if "execut" in stt:
                ls.update(status="closed", exit_price=px or ls["exit_order_price"], exit_time=now_s(self.clock.now()),
                          reconciled="")
                ls["pnl"] = round(self._leg_pnl(L, ls), 2)
                self.event(t["id"], f"leg {i + 1} CLOSED {ins.label} @ {ls['exit_price']}  Rs {ls['pnl']:,.0f}")
                continue
            age = (self.clock.now() - dt.datetime.fromisoformat(ls["exit_sent"]).replace(tzinfo=IST)).total_seconds()
            if any(x in stt for x in ("reject", "cancel", "expire")) or age > int(self.c("fill_timeout", 30)):
                if not any(x in stt for x in ("reject", "cancel", "expire")):
                    self.m.cancel(ins, ls["exit_order"])
                ls["exit_retries"] = ls.get("exit_retries", 0) + 1
                lvl = "error" if ls["exit_retries"] >= 5 else "warn"
                self.event(t["id"], f"leg {i + 1} exit {stt or 'not filled'} - retry {ls['exit_retries']}"
                                    + (" - CHECK THIS POSITION IN ICICI DIRECT" if lvl == "error" else ""), lvl)
                action = "sell" if L["side"] == "buy" else "buy"
                price = self._limit(action, self.price(ins))
                ls.update(exit_order=self.m.place(ins, action, L["qty"], price, t["product"]), exit_order_price=price,
                          exit_sent=now_s(self.clock.now()))
        if not any(ls["status"] in ("open", "exit_pending") for ls in s["legs"]):
            s["pnl"] = round(sum(self._leg_pnl(L, ls) for L, ls in zip(t["legs"], s["legs"])), 2)
            s["exit_time"] = now_s(self.clock.now())
            s["reconciled"] = ""
            self.set_status(t, s, "closed", f"ALL LEGS CLOSED  P&L Rs {s['pnl']:,.0f}  ({s.get('exit_reason')})")

    def _limit(self, action: str, ltp: float) -> float:
        buf = float(self.c("order_buffer_pct", 0.5)) / 100
        px = ltp * (1 + buf) if action == "buy" else ltp * (1 - buf)
        px = tick_round(px, up=action == "buy")
        # at least 2 ticks through the LTP, never below one tick
        px = max(px, round(ltp + 2 * TICK, 2)) if action == "buy" else max(TICK, min(px, round(ltp - 2 * TICK, 2)))
        return px

    def enter(self, t, s, ins, ltp):
        price = float(t["limit_price"]) if t["order"] == "limit" else self._limit(t["side"], ltp)
        oid = self.m.place(ins, t["side"], t["qty"], price, t["product"])
        s.update(entry_order=oid, entry_order_price=price, entry_sent=now_s(self.clock.now()),
                 instrument={"code": ins.code, "label": ins.label, "expiry": str(ins.expiry or "")})
        self.set_status(t, s, "entry_pending", f"{t['side'].upper()} {t['qty']} {ins.label} @ {price} "
                                               f"({t['order']}, LTP {ltp}) order {oid}")

    def check_entry(self, t, s, ins):
        stt, px, filled = self.m.order(ins, s["entry_order"])
        if "execut" in stt and filled >= t["qty"] or stt == "executed":
            entry = px or s["entry_order_price"]
            sl, tg = levels(t, entry)
            s.update(entry_price=entry, entry_time=now_s(self.clock.now()), qty=t["qty"], sl=sl, target=tg)
            self.set_status(t, s, "open", f"FILLED {t['side']} {t['qty']} {ins.label} @ {entry}  SL {sl or '-'}  "
                                          f"target {tg or '-'}")
            return
        if any(x in stt for x in ("reject", "cancel", "expire")):
            self.set_status(t, s, "error" if "reject" in stt else "cancelled", f"entry order {s['entry_order']}: {stt}")
            return
        if t["order"] == "market":
            age = (self.clock.now() - dt.datetime.fromisoformat(s["entry_sent"]).replace(tzinfo=IST)).total_seconds()
            if age > int(self.c("fill_timeout", 30)):
                self.m.cancel(ins, s["entry_order"])
                s["note"] = "market entry not filled - re-pricing"
                self.set_status(t, s, "waiting", f"entry order {s['entry_order']} not filled in time, cancelled; "
                                                 f"will re-price next cycle")
                return
        s["note"] = f"entry order {stt or 'pending'}"

    def manage_open(self, t, s, ins, now, flatten):
        # SL / target edits in the trades file apply to the open position
        if any(t.get(k) for k in ("stop_loss", "sl_pct", "sl_points", "target", "target_pct", "target_points")) \
                or (s.get("sl") or s.get("target")):
            sl, tg = levels(t, s["entry_price"])
            if (sl, tg) != (s.get("sl"), s.get("target")):
                self.event(t["id"], f"levels updated from trades file: SL {s.get('sl')} -> {sl}, "
                                    f"target {s.get('target')} -> {tg}")
                s["sl"], s["target"] = sl, tg
        if s["status"] == "exit_pending":
            self.check_exit(t, s, ins)
            return
        ltp = self.price(ins)
        s["ltp"] = ltp
        sign = 1 if t["side"] == "buy" else -1
        s["pnl"] = round((ltp - s["entry_price"]) * s["qty"] * sign, 2)
        reason = None
        if flatten:
            reason = "FLATTEN file"
        elif t.get("exit_now"):
            reason = "exit_now in trades file"
        elif s.get("sl") is not None and (ltp - s["sl"]) * sign <= 0:
            reason = f"stop-loss {s['sl']} hit (LTP {ltp})"
        elif s.get("target") is not None and (ltp - s["target"]) * sign >= 0:
            reason = f"target {s['target']} hit (LTP {ltp})"
        elif t["product"] == "intraday" and now.time() >= hhmm(self.c("square_off", "15:15"), dt.time(15, 15)):
            reason = f"intraday square-off {self.c('square_off', '15:15')}"
        elif ins.expiry and now.date() >= ins.expiry and now.time() >= dt.time(15, 15):
            reason = f"expiry day {ins.expiry}"
        if reason:
            self.exit(t, s, ins, ltp, reason)

    def exit(self, t, s, ins, ltp, reason):
        action = "sell" if t["side"] == "buy" else "buy"
        price = self._limit(action, ltp)
        oid = self.m.place(ins, action, s["qty"], price, t["product"])
        s.update(exit_order=oid, exit_order_price=price, exit_sent=now_s(self.clock.now()), exit_reason=reason)
        self.set_status(t, s, "exit_pending", f"EXIT ({reason}): {action.upper()} {s['qty']} {ins.label} @ {price} "
                                              f"order {oid}")

    def check_exit(self, t, s, ins):
        stt, px, filled = self.m.order(ins, s["exit_order"])
        if "execut" in stt:
            ex = px or s["exit_order_price"]
            sign = 1 if t["side"] == "buy" else -1
            s.update(exit_price=ex, exit_time=now_s(self.clock.now()),
                     pnl=round((ex - s["entry_price"]) * s["qty"] * sign, 2))
            self.set_status(t, s, "closed", f"CLOSED {ins.label} @ {ex}  P&L Rs {s['pnl']:,.0f}  ({s['exit_reason']})")
            return
        age = (self.clock.now() - dt.datetime.fromisoformat(s["exit_sent"]).replace(tzinfo=IST)).total_seconds()
        if any(x in stt for x in ("reject", "cancel", "expire")) or age > int(self.c("fill_timeout", 30)):
            if not any(x in stt for x in ("reject", "cancel", "expire")):
                self.m.cancel(ins, s["exit_order"])
            s["exit_retries"] = s.get("exit_retries", 0) + 1
            lvl = "error" if s["exit_retries"] >= 5 else "warn"
            self.event(t["id"], f"exit order {s['exit_order']} {stt or 'not filled'} - retry {s['exit_retries']}"
                                + (" - CHECK THIS POSITION IN ICICI DIRECT" if lvl == "error" else ""), lvl)
            s["status"] = "open"
            self.exit(t, s, ins, self.price(ins), s["exit_reason"])

    # ------------------------------------------------------------------ reconciliation
    def try_adopt(self, t, s, ins) -> bool:
        if not self.broker_view["fetched_at"]:
            self.reconcile()
        want = t["qty"] * (1 if t["side"] == "buy" else -1)
        have = self._broker_qty(ins)
        claimed = sum((1 if d["side"] == "buy" else -1) * self.st(d["id"]).get("qty", 0) for d in self.defs
                      if d["id"] != t["id"] and not d["ignore"] and self.st(d["id"])["status"] in ("open", "exit_pending")
                      and self.instrument(d).key == ins.key)
        if have - claimed and (have - claimed) * want >= want * want:
            avg = next((p["avg"] for p in self.broker_view["positions"] if self._match(p, ins)), None)
            entry = avg or self.price(ins)
            sl, tg = levels(t, entry)
            s.update(entry_price=entry, entry_time=now_s(self.clock.now()), qty=t["qty"], sl=sl, target=tg,
                     adopted=True, instrument={"code": ins.code, "label": ins.label, "expiry": str(ins.expiry or "")})
            self.set_status(t, s, "open", f"ADOPTED existing ICICI position {ins.label} x{t['qty']} @ {entry} "
                                          f"(no order placed)  SL {sl or '-'}  target {tg or '-'}")
            return True
        return False

    def _match(self, p: dict, ins: Instrument) -> bool:
        if p["code"] != ins.code or p["segment"] != ins.segment:
            return False
        if ins.segment == "equity":
            return True
        return p["expiry"] == str(ins.expiry) and (ins.segment == "future" or
                                                   (p["strike"] == ins.strike and p["right"] == ins.right))

    def _broker_qty(self, ins) -> int:
        return sum(p["qty"] for p in self.broker_view["positions"] if self._match(p, ins))

    def reconcile(self):
        self._last_reconcile = time.time()
        try:
            pos = self.m.positions()
        except BrokerError as e:
            self.broker_view["error"] = str(e)
            self.event("-", f"could not fetch ICICI positions: {e}", "warn")
            return
        if pos is None:
            return
        self.broker_view = {"fetched_at": now_s(self.clock.now()), "positions": pos, "error": None}
        units = []                                   # (trade, trade_state, unit_state, instrument, signed qty, leg no)
        for t in self.defs:
            s = self.st(t["id"])
            if t["ignore"] or s["status"] not in ("open", "exit_pending"):
                continue
            if t.get("legs"):
                for i, (L, ls) in enumerate(zip(t["legs"], s.get("legs", []))):
                    if ls["status"] in ("open", "exit_pending"):
                        units.append((t, s, ls, self.leg_ins(t, s, i), (1 if L["side"] == "buy" else -1) * L["qty"], i + 1))
            else:
                units.append((t, s, s, self.instrument(t), (1 if t["side"] == "buy" else -1) * s.get("qty", 0), None))
        expected: dict[tuple, int] = {}
        for _, _, _, ins, q, _ in units:
            expected[ins.key] = expected.get(ins.key, 0) + q
        for t, s, us, ins, q, leg in units:
            have, want = self._broker_qty(ins), expected[ins.key]
            mkey = f"{t['id']}.{leg}" if leg else t["id"]
            tag = f"leg {leg} " if leg else ""
            if have == want:
                us["reconciled"] = f"matched: ICICI shows {have}"
                self._missing.pop(mkey, None)
            elif have == 0:
                n = self._missing[mkey] = self._missing.get(mkey, 0) + 1
                us["reconciled"] = f"NOT FOUND at ICICI (check {n}/2)"
                if n >= 2 and us["status"] == "open":
                    if leg:
                        us["status"] = "closed_outside"
                        self.event(t["id"], f"{tag}{ins.label} no longer open at ICICI - closed outside the dealer", "warn")
                    else:
                        self.set_status(t, s, "closed_outside", f"{ins.label} no longer open at ICICI - closed outside "
                                                                f"the dealer; no longer managed")
            elif abs(have) > abs(want) and have * want > 0:
                us["reconciled"] = f"matched (ICICI shows {have}, more than the dealer's {want} - other positions)"
            else:
                msg = f"MISMATCH: dealer expects {want}, ICICI shows {have}"
                if us.get("reconciled") != msg:                     # log only when it changes
                    self.event(t["id"], tag + msg, "warn")
                us["reconciled"] = msg
        for t in self.defs:                          # multi-leg summary line
            s = self.st(t["id"])
            if t.get("legs") and s["status"] in ("open", "exit_pending"):
                legs = s.get("legs", [])
                if legs and all(ls["status"] == "closed_outside" for ls in legs):
                    self.set_status(t, s, "closed_outside", "all legs closed outside the dealer; no longer managed")
                bad = [f"leg {i + 1}: {ls.get('reconciled')}" for i, ls in enumerate(legs)
                       if ls["status"] in ("open", "exit_pending") and not str(ls.get("reconciled", "")).startswith("matched")]
                gone = [f"leg {i + 1} closed outside" for i, ls in enumerate(legs) if ls["status"] == "closed_outside"]
                s["reconciled"] = "; ".join(bad + gone) if bad or gone else f"all {len(legs)} legs matched"

    # ------------------------------------------------------------------ end of day
    def final_update(self, now):
        self.event("-", "final update of the day")
        for t in self.defs:
            if t["ignore"]:
                continue
            s = self.st(t["id"])
            if t.get("legs"):
                if s["status"] in ("open", "exit_pending"):
                    try:
                        for i, (L, ls) in enumerate(zip(t["legs"], s["legs"])):
                            if ls["status"] in ("open", "exit_pending"):
                                ls["ltp"] = self.price(self.leg_ins(t, s, i))
                            ls["pnl"] = round(self._leg_pnl(L, ls), 2)
                        s["pnl"] = round(sum(ls.get("pnl", 0) for ls in s["legs"]), 2)
                    except BrokerError as e:
                        self.event(t["id"], f"final price failed: {e}", "warn")
                    if t["product"] == "intraday":
                        self.event(t["id"], "INTRADAY TRADE STILL OPEN AFTER THE CLOSE - check ICICI Direct", "error")
                elif s["status"] == "entry_pending":
                    filled = [i + 1 for i, ls in enumerate(s["legs"]) if ls["status"] == "open"]
                    if filled:
                        s["status"] = "open"
                        self.event(t["id"], f"ONLY LEGS {filled} FILLED by the close - holding them; check ICICI Direct",
                                   "error")
                    else:
                        for ls in s["legs"]:
                            ls["status"] = "waiting"
                        self.set_status(t, s, "waiting" if t["product"] == "positional" else "expired",
                                        "day orders not filled by the close")
                continue
            if s["status"] in ("open", "exit_pending"):
                try:
                    ins = self.instrument(t)
                    s["ltp"] = self.price(ins)
                    sign = 1 if t["side"] == "buy" else -1
                    s["pnl"] = round((s["ltp"] - s["entry_price"]) * s["qty"] * sign, 2)
                except BrokerError as e:
                    self.event(t["id"], f"final price failed: {e}", "warn")
                if t["product"] == "intraday":
                    self.event(t["id"], "INTRADAY TRADE STILL OPEN AFTER THE CLOSE - check ICICI Direct", "error")
            elif s["status"] == "entry_pending":
                if t["product"] == "positional":
                    self.set_status(t, s, "waiting", "day order not filled by the close - will re-place next session")
                else:
                    self.set_status(t, s, "expired", "day order not filled by the close - expired")
            elif s["status"] == "waiting" and t["product"] == "intraday" and t["enabled"]:
                s["note"] = "not entered today"
        if self.mode == "live":
            self.reconcile()
        self.state["final_done"] = now.date().isoformat()
        self.state["day_summary"] = self.totals()
        self._save_state()
        self.write_status("final", now)
        self.event("-", "final update done - idling until the next trading day (no API calls)")

    # ------------------------------------------------------------------ status file
    def totals(self) -> dict:
        ignored = {t["id"] for t in self.defs if t["ignore"]}
        live = [s for k, s in self.state["trades"].items() if k not in ignored]
        realized = sum(s.get("pnl", 0) for s in live if s["status"] == "closed")
        open_ = sum(s.get("pnl", 0) for s in live if s["status"] in ("open", "exit_pending"))
        return {"realized": round(realized, 2), "open": round(open_, 2), "total": round(realized + open_, 2)}

    def write_status(self, phase, now):
        rows = []
        for t in self.defs:
            s = self.state["trades"].get(t["id"], {"status": "waiting", "history": []})
            legs_out = []
            if t.get("legs"):
                label = f"{t['symbol']} - {len(t['legs'])} legs"
                for i, L in enumerate(t["legs"]):
                    ls = (s.get("legs") or [{}] * len(t["legs"]))[i] if i < len(s.get("legs") or []) else {}
                    try:
                        ll = self.leg_ins(t, {**s, "legs": s.get("legs") or [{} for _ in t["legs"]]}, i).label
                    except (BrokerError, IndexError) as e:
                        ll = f"{L['symbol']} ({e})"
                    legs_out.append({"leg": i + 1, "instrument": ll, "side": L["side"], "qty": L["qty"],
                                     "status": ls.get("status", "waiting"), "entry_price": ls.get("entry_price"),
                                     "ltp": ls.get("ltp"), "exit_price": ls.get("exit_price"), "pnl": ls.get("pnl"),
                                     "reconciled": ls.get("reconciled", "")})
            else:
                try:
                    label = self.instrument(t).label
                except BrokerError as e:
                    label = f"{t['symbol']} ({e})"
            rows.append({"legs": legs_out,
                "sl_rs": s.get("sl_rs"), "target_rs": s.get("target_rs"), "premium": s.get("premium"),
                "id": t["id"], "name": t.get("name", ""), "instrument": label, "segment": t["segment"],
                "side": t["side"], "qty": t["qty"], "product": t["product"], "order": t["order"],
                "limit_price": t.get("limit_price"), "enabled": t["enabled"], "ignore": t["ignore"],
                "status": "ignored" if t["ignore"] else s["status"], "underlying_status": s["status"],
                "note": s.get("note", ""), "ltp": s.get("ltp"), "entry_price": s.get("entry_price"),
                "entry_time": s.get("entry_time"), "sl": s.get("sl"), "target": s.get("target"),
                "exit_price": s.get("exit_price"), "exit_time": s.get("exit_time"), "exit_reason": s.get("exit_reason"),
                "pnl": s.get("pnl"), "reconciled": s.get("reconciled", "paper - not compared" if self.mode != "live" else ""),
                "adopted": s.get("adopted", False), "history": s.get("history", [])[-10:],
            })
        write_json(STATUS_FILE, {
            "updated_at": now_s(now), "mode": self.mode, "phase": phase,
            "paused": PAUSE_FILE.exists(), "flatten": FLATTEN_FILE.exists(),
            "defs_file": str(self.defs_path), "defs_error": self.def_error,
            "settings": {k: self.cfg.get(k) for k in ("poll_seconds", "reconcile_seconds", "square_off", "final_update")},
            "totals": self.totals(), "trades": rows, "broker": self.broker_view,
            "events": self.events[-60:][::-1],
        })


# ============================================================================ entry point
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("trades", nargs="?", default=str(HERE / "trades.toml"))
    ap.add_argument("--mode", choices=["sim", "paper", "live"])
    ap.add_argument("--yes", action="store_true", help="skip the LIVE confirmation")
    ap.add_argument("--fresh", action="store_true", help="ignore the saved state and start clean")
    a = ap.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(message)s", datefmt="%H:%M:%S",
                        handlers=[logging.StreamHandler(sys.stdout),
                                  logging.FileHandler(HERE / "dealer.log", encoding="utf-8")])
    path = Path(a.trades)
    cfg, defs = load_defs(path)
    mode = a.mode or str(cfg.get("mode", "paper")).lower()
    if a.fresh and STATE_FILE.exists():
        STATE_FILE.rename(STATE_FILE.with_name(f"dealer_state_{dt.datetime.now():%Y%m%d_%H%M%S}.bak.json"))

    if mode == "sim":
        day = dt.date.today()
        while day.weekday() >= 5:                       # simulate the next weekday
            day += dt.timedelta(days=1)
        clock = SimClock(dt.datetime.combine(day, dt.time(9, 10), tzinfo=IST))
        starts = {}
        for t in defs:
            starts[Instrument(t, t["symbol"], dt.date.today()).label] = float(t.get("limit_price") or 100)
        market = PaperMarket(None, SimQuotes(clock, start=starts))
        d = Dealer(path, market, clock, mode)
        d.stop_after_final = True
    else:
        os.chdir(ROOT)
        from run import breeze_from_env
        real = BreezeMarket(breeze_from_env())
        if mode == "paper":
            market = PaperMarket(real)
        else:
            if not a.yes:
                print(f"LIVE DEALER: {len(defs)} trade(s) in {path.name} will be placed with REAL orders.")
                if input("Type LIVE to continue: ").strip() != "LIVE":
                    raise SystemExit("aborted")
            market = real
        d = Dealer(path, market, Clock(), mode)
    print(f"status file: {STATUS_FILE}\nopen index.php in this folder to watch it (see README)")
    d.run()


if __name__ == "__main__":
    main()
