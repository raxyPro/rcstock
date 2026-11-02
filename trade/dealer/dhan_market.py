"""
Dhan (DhanHQ v2 REST API) for the dealer: instrument lookup, orders, positions, and LTP as a fallback.

Keys: DHAN_CLIENT_ID and DHAN_ACCESS_TOKEN (environment, Windows variables, or the .env files - see tdef/db.py).
Instruments come from Dhan's scrip master CSV, downloaded once a day to %LOCALAPPDATA%\\autotrade\\dhan\\.

Field names follow Dhan's official Python SDK (dhanhq 2.x): POST /orders with transactionType,
exchangeSegment, productType, orderType, validity, securityId, quantity, price; GET /orders/{id} returns
orderStatus (TRANSIT, PENDING, PART_TRADED, TRADED, REJECTED, CANCELLED, EXPIRED), filledQty,
averageTradedPrice. NOT yet tested against a live Dhan account - place one small order first.
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import json
import logging
import os
from pathlib import Path

log = logging.getLogger("dealer.dhan")

BASE = "https://api.dhan.co/v2"
SCRIP_URL = "https://images.dhan.co/api-data/api-scrip-master.csv"
CACHE_DIR = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "autotrade" / "dhan"
DONE = {"TRADED"}
DEAD = {"REJECTED", "CANCELLED", "EXPIRED"}


class DhanError(Exception):
    pass


class ScripMaster:
    """NSE rows of Dhan's scrip master, indexed for equity and F&O lookups."""

    def __init__(self, text: str | None = None, path: Path | None = None):
        self.eq: dict[str, dict] = {}
        self.fo: dict[tuple, dict] = {}
        self.by_id: dict[str, dict] = {}       # security id -> {symbol, segment, expiry, strike, right, lot}
        if text is None:
            text = (path or self.cached_path()).read_text(encoding="utf-8-sig", errors="replace")
        self._load(text)

    @staticmethod
    def cached_path(day: dt.date | None = None) -> Path:
        return CACHE_DIR / f"scrip_master_{(day or dt.date.today()):%Y%m%d}.csv"

    @classmethod
    def load_or_download(cls) -> "ScripMaster":
        p = cls.cached_path()
        if not p.exists():
            import requests
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            log.info("downloading the Dhan scrip master ...")
            r = requests.get(SCRIP_URL, timeout=120)
            if r.status_code != 200:
                raise DhanError(f"scrip master download failed: HTTP {r.status_code}")
            p.write_bytes(r.content)
            for old in CACHE_DIR.glob("scrip_master_*.csv"):          # keep only today's file
                if old != p:
                    try:
                        old.unlink()
                    except OSError:
                        pass
        return cls(path=p)

    def _load(self, text: str):
        rd = csv.DictReader(io.StringIO(text))
        for r in rd:
            r = {(k or "").strip(): (v or "").strip() for k, v in r.items()}
            if r.get("SEM_EXM_EXCH_ID") != "NSE":
                continue
            seg = r.get("SEM_SEGMENT")
            inst = r.get("SEM_INSTRUMENT_NAME", "").upper()
            tsym = r.get("SEM_TRADING_SYMBOL", "").upper()
            row = {"security_id": r.get("SEM_SMST_SECURITY_ID"), "trading_symbol": r.get("SEM_TRADING_SYMBOL"),
                   "lot": _int(r.get("SEM_LOT_UNITS")), "tick": _float(r.get("SEM_TICK_SIZE")) or 0.05}
            if seg == "E" and inst in ("EQUITY", "") and r.get("SEM_SERIES", "EQ") in ("EQ", "BE", ""):
                self.eq.setdefault(tsym, row)
                self.by_id[row["security_id"]] = {"symbol": tsym, "segment": "equity", "expiry": None, "strike": None,
                                                  "right": None, "lot": 1}
            elif seg == "D" and inst in ("OPTSTK", "OPTIDX", "FUTSTK", "FUTIDX"):
                under = tsym.split("-")[0]
                exp = r.get("SEM_EXPIRY_DATE", "")[:10]
                if inst.startswith("FUT"):
                    self.fo[(under, "future", exp, 0.0, "")] = row
                    self.by_id[row["security_id"]] = {"symbol": under, "segment": "future", "expiry": exp,
                                                      "strike": None, "right": None, "lot": row["lot"]}
                else:
                    right = {"CE": "call", "PE": "put"}.get(r.get("SEM_OPTION_TYPE", "").upper(), "")
                    strike = round(_float(r.get("SEM_STRIKE_PRICE")) or 0, 2)
                    self.fo[(under, "option", exp, strike, right)] = row
                    self.by_id[row["security_id"]] = {"symbol": under, "segment": "option", "expiry": exp,
                                                      "strike": strike, "right": right, "lot": row["lot"]}

    def find(self, leg: dict) -> dict:
        sym = leg["symbol"].upper()
        if leg["segment"] == "equity":
            row = self.eq.get(sym)
        elif leg["segment"] == "future":
            row = self.fo.get((sym, "future", leg["expiry"], 0.0, ""))
        else:
            row = self.fo.get((sym, "option", leg["expiry"], round(float(leg["strike"]), 2), leg["right"]))
        if not row:
            what = sym if leg["segment"] == "equity" else f"{sym} {leg['expiry']} {leg.get('strike') or ''} {leg.get('right') or 'FUT'}"
            near = sorted({k[2] for k in self.fo if k[0] == sym and k[1] == leg["segment"]})[:6] if leg["segment"] != "equity" else []
            raise DhanError(f"Dhan has no contract {what.strip()}" + (f" (its expiries: {', '.join(near)})" if near else ""))
        return {**row, "exchange_segment": "NSE_EQ" if leg["segment"] == "equity" else "NSE_FNO"}


def _int(v):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None


def _float(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


class DhanMarket:
    def __init__(self, client_id: str, token: str, scrips: ScripMaster | None = None, session=None):
        if not client_id or not token:
            raise DhanError("set DHAN_CLIENT_ID and DHAN_ACCESS_TOKEN")
        import requests
        self.client_id = client_id
        self.s = session or requests.Session()
        self.s.headers.update({"access-token": token, "client-id": client_id,
                               "Content-Type": "application/json", "Accept": "application/json"})
        self._scrips = scrips

    @property
    def scrips(self) -> ScripMaster:
        if self._scrips is None:
            self._scrips = ScripMaster.load_or_download()
        return self._scrips

    def _call(self, method: str, path: str, body: dict | None = None):
        if body is not None:
            body = {**body, "dhanClientId": self.client_id}
        r = self.s.request(method, BASE + path, data=json.dumps(body) if body is not None else None, timeout=20)
        try:
            data = r.json() if r.content else {}
        except ValueError:
            data = {"raw": r.text[:300]}
        if r.status_code in (401, 403):
            raise DhanError(f"Dhan refused the call ({r.status_code}) - DHAN_ACCESS_TOKEN expired or wrong")
        if not 200 <= r.status_code < 300:
            msg = data.get("errorMessage") or data.get("remarks") or data if isinstance(data, dict) else data
            raise DhanError(f"Dhan {method} {path}: HTTP {r.status_code} {msg}")
        return data

    def check(self) -> str:
        """Light login check: the fund limit call."""
        d = self._call("GET", "/fundlimit")
        return f"connected (available {d.get('availabelBalance', d.get('availableBalance', '?'))})" if isinstance(d, dict) else "connected"

    def contract(self, leg: dict) -> dict:
        if leg.get("dhan_security_id"):              # closing a Dhan position: its own security id
            return {"security_id": str(leg["dhan_security_id"]), "trading_symbol": leg.get("symbol"),
                    "exchange_segment": leg.get("dhan_segment") or ("NSE_EQ" if leg["segment"] == "equity" else "NSE_FNO")}
        return self.scrips.find(leg)

    @staticmethod
    def product(leg: dict, close: str) -> str:
        if leg.get("product"):                       # closing a position: same product as the position
            return str(leg["product"]).upper()
        if close == "eod":
            return "INTRADAY"
        return "CNC" if leg["segment"] == "equity" else "MARGIN"

    def place(self, leg: dict, contract: dict, action: str, qty: int, price: float, close: str, tag: str) -> str:
        body = {"transactionType": action.upper(), "exchangeSegment": contract["exchange_segment"],
                "productType": self.product(leg, close), "orderType": "LIMIT", "validity": "DAY",
                "securityId": str(contract["security_id"]), "quantity": int(qty), "disclosedQuantity": 0,
                "price": float(price), "triggerPrice": 0.0, "afterMarketOrder": False,
                "correlationId": tag[:25]}
        d = self._call("POST", "/orders", body)
        oid = (d or {}).get("orderId")
        if not oid:
            raise DhanError(f"order not accepted: {d}")
        st = str(d.get("orderStatus", "")).upper()
        if st in DEAD:
            raise DhanError(f"order {oid} {st}: {d.get('omsErrorDescription') or ''}".strip())
        return str(oid)

    def order(self, order_id: str) -> tuple[str, float | None, int, str]:
        """-> (status: open | filled | dead, average price, filled qty, broker text)."""
        d = self._call("GET", f"/orders/{order_id}")
        if isinstance(d, list):
            d = d[0] if d else {}
        st = str(d.get("orderStatus", "")).upper()
        filled = _int(d.get("filledQty")) or 0
        avg = _float(d.get("averageTradedPrice")) or None
        state = "filled" if st in DONE else ("dead" if st in DEAD else "open")
        return state, avg, filled, f"{st} {d.get('omsErrorDescription') or ''}".strip()

    def cancel(self, order_id: str):
        try:
            self._call("DELETE", f"/orders/{order_id}")
        except DhanError as e:
            log.warning("cancel %s: %s", order_id, e)

    def _instrument(self, r: dict) -> dict:
        """Symbol / segment / expiry / strike / right of a position or holding row, from the scrip master
        by security id, else from the row itself (tradingSymbol like NIFTY-Dec2026-21000-PE)."""
        sid = str(r.get("securityId") or "")
        try:
            known = self.scrips.by_id.get(sid)
        except Exception:  # noqa: BLE001  (scrip master not downloadable)
            known = None
        if known:
            return dict(known)
        tsym = str(r.get("tradingSymbol") or "").upper()
        seg_code = str(r.get("exchangeSegment") or r.get("exchange") or "NSE_EQ").upper()
        if "FNO" not in seg_code:
            return {"symbol": tsym, "segment": "equity", "expiry": None, "strike": None, "right": None, "lot": 1}
        opt = str(r.get("drvOptionType") or "").upper()
        exp = str(r.get("drvExpiryDate") or "")[:10] or None
        if opt in ("CALL", "PUT"):
            return {"symbol": tsym.split("-")[0], "segment": "option", "expiry": exp,
                    "strike": _float(r.get("drvStrikePrice")), "right": opt.lower(), "lot": None}
        return {"symbol": tsym.split("-")[0], "segment": "future", "expiry": exp, "strike": None, "right": None, "lot": None}

    def positions(self) -> list[dict]:
        """Open positions for the day (netQty != 0), one row each."""
        d = self._call("GET", "/positions")
        rows = d if isinstance(d, list) else (d.get("data") or [])
        out = []
        for r in rows:
            net = _int(r.get("netQty")) or 0
            if not net:
                continue
            ins = self._instrument(r)
            avg = _float(r.get("buyAvg") if net > 0 else r.get("sellAvg")) or _float(r.get("costPrice")) or 0.0
            upl = _float(r.get("unrealizedProfit"))
            ltp = round(avg + upl / net, 2) if upl is not None and net else None
            out.append({**ins, "kind": "position", "security_id": str(r.get("securityId")),
                        "dhan_segment": r.get("exchangeSegment"), "product": r.get("productType"),
                        "net_qty": net, "avg": avg, "ltp": ltp, "pnl": upl, "trading_symbol": r.get("tradingSymbol")})
        return out

    def holdings(self) -> list[dict]:
        """Delivery holdings (bought on earlier days)."""
        try:
            d = self._call("GET", "/holdings")
        except DhanError as e:
            if "no holding" in str(e).lower() or "DH-1111" in str(e):    # Dhan answers 'no holdings' as an error
                return []
            raise
        rows = d if isinstance(d, list) else (d.get("data") or [])
        out = []
        for r in rows:
            qty = _int(r.get("availableQty"))
            qty = qty if qty is not None else (_int(r.get("totalQty")) or 0)
            if qty <= 0:
                continue
            ins = self._instrument({**r, "exchangeSegment": "NSE_EQ"})
            avg = _float(r.get("avgCostPrice")) or 0.0
            ltp = _float(r.get("lastTradedPrice") or r.get("ltp"))
            out.append({**ins, "kind": "holding", "security_id": str(r.get("securityId")), "dhan_segment": "NSE_EQ",
                        "product": "CNC", "net_qty": qty, "avg": avg, "ltp": ltp,
                        "pnl": round((ltp - avg) * qty, 2) if ltp else None, "trading_symbol": r.get("tradingSymbol"),
                        "total_qty": _int(r.get("totalQty"))})
        return out

    def ltp(self, contract: dict) -> float:
        """Needs Dhan's market-data plan; the dealer uses ICICI quotes first."""
        seg, sid = contract["exchange_segment"], int(contract["security_id"])
        d = self._call("POST", "/marketfeed/ltp", {seg: [sid]})
        try:
            data = d.get("data", d)
            return float(data[seg][str(sid)]["last_price"])
        except (KeyError, TypeError, ValueError):
            raise DhanError(f"no Dhan LTP for {contract.get('trading_symbol')}: {str(d)[:200]}") from None
