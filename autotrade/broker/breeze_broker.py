"""ICICI Breeze implementation of the Broker interface."""
from __future__ import annotations

import datetime as dt
import logging
import re
import time

import breeze_connect.breeze_connect as _bc_mod
from breeze_connect import BreezeConnect

from .base import Broker, BrokerError, Contract, Fill, OrderError

log = logging.getLogger("breeze")

DONE = {"executed", "complete", "completed", "filled"}
DEAD = {"rejected", "cancelled", "canceled", "expired", "failed"}


def _expiry(d: dt.date) -> str:
    return f"{d.isoformat()}T06:00:00.000Z"


def _ok(resp, what: str):
    if not isinstance(resp, dict):
        raise BrokerError(f"{what}: no response")
    if resp.get("Status") != 200 or resp.get("Error"):
        raise BrokerError(f"{what}: {resp.get('Error') or resp}")
    return resp.get("Success")


class _HttpSpy:
    """Stands in for the `requests` module inside the Breeze SDK and remembers the last
    raw HTTP response, so a blank reply can be reported with its real status code."""

    def __init__(self, real):
        self._real = real
        self.last = None

    def __getattr__(self, name):
        return getattr(self._real, name)

    def _wrap(self, fn, *a, **kw):
        kw.setdefault("timeout", 15)
        r = fn(*a, **kw)
        self.last = r
        return r

    def get(self, *a, **kw):
        return self._wrap(self._real.get, *a, **kw)

    def post(self, *a, **kw):
        return self._wrap(self._real.post, *a, **kw)

    def put(self, *a, **kw):
        return self._wrap(self._real.put, *a, **kw)

    def delete(self, *a, **kw):
        return self._wrap(self._real.delete, *a, **kw)


if not isinstance(getattr(_bc_mod, "requests", None), _HttpSpy):
    _bc_mod.requests = _HttpSpy(_bc_mod.requests)
HTTP = _bc_mod.requests


def last_http() -> str:
    r = HTTP.last
    if r is None:
        return "no HTTP response"
    body = (r.text or "").strip().replace("\n", " ")[:160]
    return f"HTTP {r.status_code}, body {body!r}" if body else f"HTTP {r.status_code}, empty body"


class _SafeSDK:
    """Proxy around BreezeConnect: any exception from an SDK call becomes BrokerError,
    so a blank/non-JSON reply from ICICI is retried by the engine instead of crashing it."""

    def __init__(self, sdk):
        self._sdk = sdk

    def __getattr__(self, name):
        fn = getattr(self._sdk, name)
        if not callable(fn):
            return fn

        def call(*a, **kw):
            try:
                return fn(*a, **kw)
            except BrokerError:
                raise
            except Exception as e:  # noqa: BLE001
                raise BrokerError(f"{name}: {e} [{last_http()}]") from e
        return call


class BreezeBroker(Broker):
    def __init__(self, api_key: str, api_secret: str, session_token: str, fill_timeout: int = 30):
        self.b = BreezeConnect(api_key=api_key)
        self.b.generate_session(api_secret=api_secret, session_token=session_token)
        self.b = _SafeSDK(self.b)
        self.fill_timeout = fill_timeout
        log.info("Breeze session ready")

    # ------------------------------------------------------------ quotes
    QUOTE_TRIES = 3

    def _retry(self, fn, what):
        err = None
        for i in range(self.QUOTE_TRIES):
            try:
                return fn()
            except BrokerError as e:
                err = e
                if i < self.QUOTE_TRIES - 1:
                    time.sleep(0.4 * (i + 1))
        raise err

    def spot(self, underlying: str) -> float:
        return self._retry(lambda: self._spot(underlying), "spot")

    def option_ltp(self, c: Contract) -> float:
        return self._retry(lambda: self._option_ltp(c), c.label)

    def _spot(self, underlying: str) -> float:
        rows = _ok(self.b.get_quotes(stock_code=underlying, exchange_code="NSE", expiry_date="",
                                     product_type="cash", right="", strike_price=""), "spot")
        if not rows:
            raise BrokerError("spot: empty")
        return float(rows[0]["ltp"])

    def _option_ltp(self, c: Contract) -> float:
        rows = _ok(self.b.get_quotes(stock_code=c.underlying, exchange_code="NFO",
                                     expiry_date=_expiry(c.expiry), product_type="options",
                                     right=c.right, strike_price=str(c.strike)), f"quote {c.label}")
        if not rows:
            raise BrokerError(f"quote {c.label}: empty")
        return float(rows[0]["ltp"])

    def expiry_exists(self, underlying: str, expiry: dt.date) -> bool:
        try:
            rows = _ok(self.b.get_option_chain_quotes(stock_code=underlying, exchange_code="NFO",
                                                      expiry_date=_expiry(expiry), product_type="options",
                                                      right="call", strike_price=""), "chain")
            return bool(rows)
        except BrokerError:
            return False

    def positions(self) -> list:
        return _ok(self.b.get_portfolio_positions(), "positions") or []

    # ------------------------------------------------------------ orders
    def buy(self, c: Contract, qty: int, tag: str) -> Fill:
        return self._order(c, "buy", qty, tag)

    def sell(self, c: Contract, qty: int, tag: str) -> Fill:
        return self._order(c, "sell", qty, tag)

    def _order(self, c: Contract, action: str, qty: int, tag: str) -> Fill:
        # order_type "market": the SDK converts it to an aggressive limit order.
        resp = self.b.place_order(stock_code=c.underlying, exchange_code="NFO", product="options",
                                  action=action, order_type="market", stoploss="", quantity=str(qty),
                                  price="", validity="day", validity_date="", disclosed_quantity="0",
                                  expiry_date=_expiry(c.expiry), right=c.right,
                                  strike_price=str(c.strike), user_remark="")   # ICICI rejects non-alphanumeric remarks; leave blank
        data = _ok(resp, f"{action} {c.label}")
        order_id = (data or {}).get("order_id")
        if not order_id:
            raise OrderError(f"{action} {c.label}: no order_id in {resp}")
        log.info("%s %s x%d placed, order %s", action.upper(), c.label, qty, order_id)
        return self._wait_fill(order_id, qty, f"{action} {c.label}")

    def _wait_fill(self, order_id: str, qty: int, what: str) -> Fill:
        deadline = time.time() + self.fill_timeout
        last = None
        while time.time() < deadline:
            try:
                rows = _ok(self.b.get_order_detail(exchange_code="NFO", order_id=order_id), "order detail")
                row = rows[0] if rows else {}
                last = row
                st = str(row.get("status", "")).strip().lower()
                if st in DONE:
                    px = row.get("average_price") or row.get("price")
                    return Fill(order_id, float(px), qty)
                if st in DEAD:
                    raise OrderError(f"{what}: {st} ({row.get('cancellation_reason') or row})")
            except BrokerError as e:
                if isinstance(e, OrderError):
                    raise
                log.warning("order poll failed: %s", e)
            time.sleep(1)
        try:
            self.b.cancel_order(exchange_code="NFO", order_id=order_id)
        except Exception as e:  # noqa: BLE001
            log.error("cancel %s failed: %s", order_id, e)
        raise OrderError(f"{what}: not filled in {self.fill_timeout}s, cancelled (last: {last})")
