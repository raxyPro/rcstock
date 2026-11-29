"""
Breeze terminal - the backend behind the Flask pages.

Everything that talks to ICICI lives here, so app.py only deals with HTTP.
  - connection (live Breeze or the built-in demo market)
  - positions / trades / orders
  - stock page data (cash, futures, option chains) with a cache per symbol
  - strategies: baskets of legs that are placed together and then tracked
"""
from __future__ import annotations

import datetime as dt
import json
import logging
import os
import threading
import time
import urllib.parse
import uuid
from pathlib import Path

log = logging.getLogger("terminal")

HERE = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "autotrade" / "terminal"
CACHE_DIR = DATA_DIR / "cache"
CONFIG_FILE = DATA_DIR / "config.json"          # settings: last ICICI profile used, dry run
STRATEGY_FILE = DATA_DIR / "strategies.json"
LEGACY_ACCOUNT = os.environ.get("TERMINAL_LEGACY_ACCOUNT", "ic-rax")   # owner of the data saved before accounts existed


def account_key(name: str) -> str:
    """Folder-safe account name (the libs profile: ic-rax, rc-llp ...)."""
    import re
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", str(name or "").strip()) or LEGACY_ACCOUNT


def migrate_legacy(base: Path, dest: Path) -> None:
    """Data saved before accounts existed (one store for every login) -> dest (LEGACY_ACCOUNT's folder).
    The old files are kept, renamed *.before-accounts, as a backup."""
    import shutil
    import sqlite3
    old_db = base / "trade_analysis.db"
    if old_db.exists():
        src = sqlite3.connect(old_db)
        dst = sqlite3.connect(dest / "trade_analysis.db")
        with dst:
            src.backup(dst)                                  # complete copy, including what is still in the -wal file
        src.close(); dst.close()
    for name in ("strategies.json", "eventbot.db"):
        if (base / name).exists() and not (dest / name).exists():
            shutil.copy2(base / name, dest / name)
    for name in ("trade_analysis.db", "trade_analysis.db-wal", "trade_analysis.db-shm", "strategies.json",
                 "eventbot.db", "eventbot.db-wal", "eventbot.db-shm"):
        p = base / name
        if p.exists():
            try:
                p.rename(base / (name + ".before-accounts"))
            except OSError:
                pass

INDEX_INFO = {      # ICICI code -> strike step, lot size, weekly expiries?
    "NIFTY": {"step": 50, "lot": 65, "weekly": True},
    "CNXBAN": {"step": 100, "lot": 30, "weekly": False},
    "NIFFIN": {"step": 50, "lot": 60, "weekly": False},
    "NIFSEL": {"step": 25, "lot": 140, "weekly": False},
}
OPEN_STATES = {"ordered", "requested", "partially executed", "pending", "open", "placed"}
DONE_STATES = {"executed", "complete", "completed", "filled"}
DEAD_STATES = {"rejected", "cancelled", "canceled", "expired", "failed"}


class ApiError(Exception):
    pass


class NotLoggedIn(ApiError):
    """The chosen profile has no login today in rcstock\\libs."""

    def __init__(self, profile: str, info: dict):
        self.profile, self.info = profile, info
        last = f" (last login {info.get('last_login')})" if info.get("last_login") else ""
        super().__init__(f"{profile} is not logged in today{last}. Log in from rcstock\\libs first:  "
                         f"libs\\login.bat {profile}  - or get today's token and paste it here.")


# ------------------------------------------------------------------ helpers
def iso_expiry(d: str | dt.date) -> str:
    """'2026-10-27' / '27-Oct-2026' / date -> Breeze's '2026-10-27T06:00:00.000Z'."""
    return f"{to_date(d).isoformat()}T06:00:00.000Z"


def to_date(v) -> dt.date:
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    s = str(v).strip()
    head = s.split("T")[0].split(" ")[0]          # '2026-10-27T06:00..' / '27-Oct-2026 00:00:00'
    for fmt in ("%Y-%m-%d", "%d-%b-%Y", "%d-%B-%Y", "%d/%m/%Y"):
        try:
            return dt.datetime.strptime(head, fmt).date()
        except ValueError:
            pass
    raise ValueError(f"bad date {v!r}")


def num(v, default=0.0) -> float:
    try:
        return float(str(v).replace(",", "")) if v not in (None, "") else default
    except (TypeError, ValueError):
        return default


def lower_keys(row: dict) -> dict:
    return {str(k).strip().lower(): v for k, v in (row or {}).items()}


def ok(resp, what: str):
    if not isinstance(resp, dict):
        raise ApiError(f"{what}: no response from ICICI")
    if "no data found" in str(resp.get("Error") or "").lower():
        return []                       # ICICI's way of saying "empty list"
    if resp.get("Status") not in (200, "200") or resp.get("Error"):
        raise ApiError(f"{what}: {resp.get('Error') or resp}")
    return resp.get("Success")


def atomic_write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    text = json.dumps(data, indent=2, default=str)
    for i in range(5):                       # Dropbox/antivirus can hold the file for a moment
        try:
            tmp.write_text(text, encoding="utf-8")
            os.replace(tmp, path)
            return
        except OSError:
            time.sleep(0.1 * (i + 1))
    path.write_text(text, encoding="utf-8")


def read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def now_str() -> str:
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def leg_label(leg: dict) -> str:
    seg = leg["segment"]
    if seg == "cash":
        return f"{leg['code']} CASH"
    exp = to_date(leg["expiry"]).strftime("%d%b").upper()
    if seg == "future":
        return f"{leg['code']} {exp} FUT"
    return f"{leg['code']} {exp} {int(num(leg['strike']))} {'CE' if leg['right'] == 'call' else 'PE'}"


# ------------------------------------------------------------------ service
class Service:
    def __init__(self, demo: bool = False):
        self.demo = demo
        self.sdk = None                  # BreezeConnect (wrapped) or DemoBreeze
        self.profile = ""                # rcstock\\libs profile in use (ic-rax ...)
        self.allow_trading = True        # libs\\broker.config allow_trading of that profile
        self.customer: dict = {}
        self.funds: dict = {}
        self.connected_at: str | None = None
        self.lock = threading.RLock()    # one ICICI call at a time
        self.cache: dict[str, dict] = {}
        base = DATA_DIR / "demo" if demo else DATA_DIR      # demo data never mixes with real accounts
        self.base = base
        self.config_file, self.cache_dir = base / "config.json", base / "cache"   # shared: last profile, market data cache
        self.config = read_json(self.config_file, {})
        self.account = ""                # whose data is open: trades, tcodes, strategies, DRY RUN switch, event bot
        self.acc_dir: Path = base
        self.acc_cfg: dict = {}
        self.strategies: dict[str, dict] = {}
        self.db = None
        self.api_calls = 0
        self.open_account("demo" if demo else (self.config.get("profile") or LEGACY_ACCOUNT))

    # -------------------------------------------------------------- accounts: every account has its own data
    def open_account(self, name: str) -> None:
        """Switch to the account's own store: accounts\\<name>\\ (trade_analysis.db, strategies.json, account.json,
        eventbot.db). The first time, the data saved before accounts existed is moved to LEGACY_ACCOUNT."""
        name = account_key(name)
        if name == self.account and self.db is not None:
            return
        from tradedb import TradeDB
        d = self.base / "accounts" / name
        d.mkdir(parents=True, exist_ok=True)
        fresh = not (d / "trade_analysis.db").exists()
        if fresh and name == ("demo" if self.demo else LEGACY_ACCOUNT):
            migrate_legacy(self.base, d)
        self.account, self.acc_dir = name, d
        self.db = TradeDB(d / "trade_analysis.db")
        self.strategies = read_json(d / "strategies.json", {})
        self.acc_cfg = read_json(d / "account.json", {})
        if "dry_run" not in self.acc_cfg:                     # a new account starts on DRY RUN
            self.acc_cfg["dry_run"] = bool(self.config.get("dry_run", True)) if name == LEGACY_ACCOUNT else True
            atomic_write(d / "account.json", self.acc_cfg)
        log.info("account %s: data in %s", name, d)

    @property
    def strategy_file(self) -> Path:
        return self.acc_dir / "strategies.json"

    @property
    def dry_run(self) -> bool:
        return bool(self.acc_cfg.get("dry_run", True))

    def accounts(self) -> list[str]:
        root = self.base / "accounts"
        return sorted(p.name for p in root.iterdir() if (p / "trade_analysis.db").exists()) if root.exists() else []

    # -------------------------------------------------------------- config
    def save_config(self):
        atomic_write(self.config_file, self.config)

    def public_config(self) -> dict:
        """Connect panel: every ICICI profile in rcstock\\libs with today's login, and the last one used."""
        if self.demo:
            return {"demo": True, "profiles": [{"ok": True, "profile": "demo", "name": "pretend market", "logged_in": True,
                                                "allow_trading": True, "keys_ok": True}], "selected": "demo"}
        from tdef import ic as icx
        try:
            profiles = icx.all_info()
            default = icx.profile_name()
        except Exception as e:  # noqa: BLE001  (libs missing / broken config)
            return {"demo": False, "profiles": [], "selected": "", "error": str(e)}
        names = [p["profile"] for p in profiles]
        sel = self.config.get("profile") if self.config.get("profile") in names else (default if default in names else (names[0] if names else ""))
        return {"demo": False, "profiles": profiles, "selected": sel}

    def set_dry_run(self, on: bool):
        """DRY RUN / LIVE of the account in use (each account remembers its own)."""
        self.acc_cfg["dry_run"] = bool(on)
        atomic_write(self.acc_dir / "account.json", self.acc_cfg)

    # -------------------------------------------------------------- connection
    def connect(self, profile: str = "") -> dict:
        """Connect with an ICICI profile from rcstock\\libs, using today's login of that profile.
        Not logged in today -> NotLoggedIn (log in with libs\\login.bat <profile>, or paste the token in the page)."""
        if self.demo:
            from demo_sdk import DemoBreeze
            sdk, token, prof, allow = DemoBreeze(), "demo", "demo", True
        else:
            try:
                import sys
                sys.path.insert(0, str(HERE.parent))
                from tdef import ic as icx
                from broker.breeze_broker import _SafeSDK
                prof = icx.profile(profile or None)
                info = icx.info(prof)
                if not info.get("ok"):
                    raise ApiError(info.get("error", "profile not usable"))
                if not info.get("keys_ok"):
                    raise ApiError(f"{prof}: api key / secret missing in libs\\.env (names are in libs\\broker.config)")
                token = icx.session_token(prof)
                if not token:
                    raise NotLoggedIn(prof, info)
                import srvBreeze
                raw = srvBreeze.get_session(prof)        # today's Breeze session of the profile (made once per process)
            except (ApiError, NotLoggedIn):
                raise
            except ImportError as e:
                raise ApiError(f"cannot load the broker library ({e}) - pip install breeze-connect, and check rcstock\\libs") from e
            except Exception as e:  # noqa: BLE001
                raise ApiError(f"{profile or 'ICICI'}: could not start the session with today's login ({e}). "
                               f"The token may have expired - log in again with libs\\login.bat {profile}") from e
            sdk, allow = _SafeSDK(raw), bool(info.get("allow_trading"))
        with self.lock:
            cust = self._call(lambda: sdk.get_customer_details(api_session=token), "customer details", sdk)
            self.sdk = sdk
            self.customer = cust or {}
            try:
                self.funds = self._call(lambda: sdk.get_funds(), "funds") or {}
            except ApiError as e:
                self.funds = {"error": str(e)}
        self.connected_at = now_str()
        self.profile, self.allow_trading = prof, allow
        self.open_account(prof)                             # its own trades, tcodes, strategies, DRY RUN switch
        if not self.demo:
            self.config["profile"] = prof
        for k in ("api_key", "api_secret"):                # keys are no longer kept by the terminal
            self.config.pop(k, None)
        self.save_config()
        return self.status()

    def login_profile(self, profile: str, token_text: str) -> dict:
        """Today's token (or the redirect URL) -> rcstock\\libs login for the profile (same as login.bat), then connect."""
        if self.demo:
            return self.connect()
        from tdef import ic as icx
        ok_, msg = icx.register_token(token_text, profile)
        if not ok_:
            raise ApiError(f"{profile}: login failed - {msg}")
        import srvBreeze
        srvBreeze.get_session(icx.profile(profile), refresh=True)   # use the new token in this process
        return self.connect(profile)

    def _trading_allowed(self, what: str):
        if not self.allow_trading:
            raise ApiError(f"{what}: trading is switched off for ICICI profile {self.profile} "
                           f"(allow_trading in libs\\broker.config) - turn on DRY RUN, or use another profile")

    def disconnect(self):
        self.sdk = None
        self.profile = ""
        self.customer, self.funds, self.connected_at = {}, {}, None

    def status(self) -> dict:
        limiter = {}
        if not self.demo and self.sdk is not None:
            try:
                from broker.breeze_broker import LIMITER
                limiter = {"last_minute": LIMITER.calls_in_last_minute(), "per_minute": LIMITER.per_minute,
                           "today": LIMITER.today, "per_day": LIMITER.per_day}
            except ImportError:
                pass
        return {"connected": self.sdk is not None, "demo": self.demo, "connected_at": self.connected_at,
                "profile": self.profile, "allow_trading": self.allow_trading,
                "customer": self.customer, "funds": self.funds, "dry_run": self.dry_run, "account": self.account,
                "accounts": self.accounts(), "data_dir": str(self.acc_dir),
                "api_calls": self.api_calls, "limiter": limiter}

    def refresh_funds(self) -> dict:
        self.funds = self._call(lambda: self.sdk.get_funds(), "funds") or {}
        return self.funds

    def _call(self, fn, what, sdk=None):
        if sdk is None and self.sdk is None:
            raise ApiError("not connected - connect first")
        with self.lock:
            self.api_calls += 1
            try:
                return ok(fn(), what)
            except ApiError:
                raise
            except Exception as e:  # noqa: BLE001  (BrokerError, RateLimitError, network)
                raise ApiError(f"{what}: {e}") from e

    # -------------------------------------------------------------- positions
    def positions(self) -> list[dict]:
        rows = self._call(lambda: self.sdk.get_portfolio_positions(), "positions") or []
        out = []
        for i, raw in enumerate(rows):
            r = lower_keys(raw)
            exch = str(r.get("exchange_code", "")).upper()
            right = str(r.get("right", "")).lower()
            ptype = str(r.get("product_type", "")).lower()
            seg = "cash" if exch in ("NSE", "BSE") else ("future" if "fut" in ptype or right == "others" else "option")
            qty = int(num(r.get("quantity")))
            sign = -1 if str(r.get("action", "buy")).lower().startswith("s") else 1
            avg = num(r.get("average_price"))
            ltp = num(r.get("ltp")) or num(r.get("price"))
            expiry = ""
            if seg != "cash" and r.get("expiry_date"):
                try:
                    expiry = to_date(r["expiry_date"]).isoformat()
                except ValueError:
                    expiry = str(r["expiry_date"])
            leg = {"segment": seg, "code": str(r.get("stock_code", "")).upper(), "exchange": exch or "NFO",
                   "expiry": expiry, "strike": num(r.get("strike_price")),
                   "right": right if seg == "option" else ("others" if seg == "future" else "")}
            out.append({
                "id": f"P{i}", **leg,
                "label": leg_label(leg) if (seg == "cash" or expiry) else leg["code"],
                "product": ptype, "side": "buy" if sign > 0 else "sell", "qty": qty,
                "net_qty": sign * qty, "avg": round(avg, 2), "ltp": round(ltp, 2),
                "pnl": round((ltp - avg) * sign * qty, 2) if qty else 0.0,
                "raw": raw,
            })
        try:
            self.db.save_ltps({(p["code"] if p["segment"] == "cash" else p["label"]): p["ltp"] for p in out})
        except Exception as e:  # noqa: BLE001
            log.warning("could not store LTPs: %s", e)
        return out

    def close_positions(self, items: list[dict]) -> list[dict]:
        """items: [{id, qty, order_type, price}] - ids from the last positions() call (re-read here)."""
        current = {p["id"]: p for p in self.positions()}
        results = []
        for it in items:
            p = current.get(it.get("id"))
            if not p:
                results.append({"id": it.get("id"), "ok": False, "error": "position no longer there - refresh"})
                continue
            qty = int(num(it.get("qty"), p["qty"])) or p["qty"]
            if qty <= 0 or qty > p["qty"]:
                results.append({"id": p["id"], "ok": False, "error": f"qty must be 1..{p['qty']}"})
                continue
            leg = {k: p[k] for k in ("segment", "code", "exchange", "expiry", "strike", "right")}
            leg.update(action="sell" if p["side"] == "buy" else "buy", qty=qty,
                       order_type=it.get("order_type", "market"), price=it.get("price", ""),
                       product=self._close_product(p))
            try:
                oid = self.place_leg(leg)
                results.append({"id": p["id"], "label": p["label"], "ok": True, "order_id": oid})
            except ApiError as e:
                results.append({"id": p["id"], "label": p["label"], "ok": False, "error": str(e)})
        return results

    @staticmethod
    def _close_product(p: dict) -> str:
        if p["segment"] == "option":
            return "options"
        if p["segment"] == "future":
            return "futures"
        return p["product"] if p["product"] in ("margin", "cash", "mtf", "eatm") else "margin"

    # -------------------------------------------------------------- trades / orders
    def trades(self, frm: str, to: str, exchange: str = "NFO", source: str = "icici",
               untagged: bool = False) -> dict:
        """source 'icici': fetch the trade book, save new trades to trade_analysis.db (known order ids only get
        brokerage/taxes filled in when still 0), then return what the db holds for the range.
        source 'db': no ICICI call."""
        saved = None
        if source != "db":
            rows = self._call(lambda: self.sdk.get_trade_list(from_date=iso_expiry(frm), to_date=iso_expiry(to),
                                                             exchange_code=exchange, product_type="", action="",
                                                             stock_code=""), "trade list") or []
            moved = self.claim_trades(rows, exchange)        # this account's orders saved under another account -> here
            saved = self.db.save_trades(rows, exchange)
            saved["fetched"] = len(rows)
            if moved:
                saved["moved"] = moved
        return {"rows": self.db.trades(frm, to, exchange, untagged=untagged), "saved": saved,
                "db": str(self.db.path)}

    def claim_trades(self, rows: list[dict], exchange: str) -> dict:
        """ICICI says these orders are this account's: move any of them saved in another account's store (with their
        tcode, remark and the tcode's details) into this account. Returns {account: n moved}."""
        ids = {str(r.get("order_id")) for r in rows if r.get("order_id")}
        root = self.base / "accounts"
        if not ids or not root.exists():
            return {}
        table = "ic_trade_cash" if exchange.upper() in ("NSE", "BSE") else "ic_trade_fo"
        out = {}
        for other in root.iterdir():
            f = other / "trade_analysis.db"
            if other.name == self.account or not f.exists():
                continue
            import sqlite3
            src = sqlite3.connect(f, timeout=10)
            src.row_factory = sqlite3.Row
            try:
                q = ",".join("?" * len(ids))
                found = [dict(r) for r in src.execute(f"SELECT * FROM {table} WHERE order_id IN ({q})", list(ids))]
                if not found:
                    continue
                codes = {r["tcode"] for r in found if r.get("tcode")}
                tc = [dict(r) for r in src.execute(f"SELECT * FROM tcode WHERE code IN ({','.join('?' * len(codes))})", list(codes))] if codes else []
                with self.db.conn() as dst:
                    cols = [r[1] for r in dst.execute(f"PRAGMA table_info({table})")]
                    for r in found:
                        use = [c for c in cols if c in r]
                        dst.execute(f"INSERT OR IGNORE INTO {table} ({','.join(use)}) VALUES ({','.join('?' * len(use))})", [r[c] for c in use])
                    tcols = [r[1] for r in dst.execute("PRAGMA table_info(tcode)")]
                    for t in tc:
                        use = [c for c in tcols if c in t]
                        dst.execute(f"INSERT OR IGNORE INTO tcode ({','.join(use)}) VALUES ({','.join('?' * len(use))})", [t[c] for c in use])
                with src:
                    src.execute(f"DELETE FROM {table} WHERE order_id IN ({','.join('?' * len(found))})", [r["order_id"] for r in found])
                out[other.name] = len(found)
                log.info("moved %d %s trade(s) from account %s to %s", len(found), table, other.name, self.account)
            finally:
                src.close()
        return out

    def orders(self, frm: str, to: str, exchange: str = "NFO") -> list[dict]:
        exchanges = ["NSE", "NFO"] if exchange == "ALL" else [exchange]
        out = []
        for ex in exchanges:
            rows = self._call(lambda: self.sdk.get_order_list(exchange_code=ex, from_date=iso_expiry(frm),
                                                             to_date=iso_expiry(to)), f"{ex} order list") or []
            for raw in rows:
                r = lower_keys(raw)
                st = str(r.get("status", "")).strip().lower()
                out.append({**{k: r.get(k, "") for k in ("order_id", "order_datetime", "stock_code", "action",
                                                        "order_type", "product_type", "expiry_date", "right",
                                                        "status", "validity")},
                            "exchange_code": str(r.get("exchange_code") or ex).upper(),
                            "strike_price": num(r.get("strike_price")), "quantity": num(r.get("quantity")),
                            "price": num(r.get("price")), "average_price": num(r.get("average_price")),
                            "pending_quantity": num(r.get("pending_quantity")),
                            "open": st in OPEN_STATES})
        out.sort(key=lambda o: str(o["order_datetime"]), reverse=True)
        return out

    def order_detail(self, exchange: str, order_id: str) -> dict:
        rows = self._call(lambda: self.sdk.get_order_detail(exchange_code=exchange, order_id=order_id),
                          f"order {order_id}") or []
        return lower_keys(rows[0]) if rows else {}

    def cancel_order(self, exchange: str, order_id: str):
        if self.dry_run and str(order_id).startswith("DRY"):
            return {"message": "dry-run order cancelled"}
        self._trading_allowed(f"cancel {order_id}")
        return self._call(lambda: self.sdk.cancel_order(exchange_code=exchange, order_id=order_id), "cancel")

    def modify_order(self, exchange: str, order_id: str, order_type: str, price="", qty="") -> dict:
        if str(order_id).startswith("DRY"):
            return {"message": "dry-run order - nothing sent"}
        self._trading_allowed(f"modify {order_id}")
        order_type = order_type.lower()
        if order_type == "limit" and num(price) <= 0:
            raise ApiError("a limit price is needed")
        return self._call(lambda: self.sdk.modify_order(
            order_id=order_id, exchange_code=exchange, order_type=order_type, stoploss="",
            quantity=str(int(num(qty))) if qty not in ("", None) else "",
            price=str(round(num(price), 2)) if order_type == "limit" else "",
            validity="day", disclosed_quantity="", validity_date=""), "modify")

    # -------------------------------------------------------------- placing
    def place_leg(self, leg: dict) -> str:
        """leg: segment cash|future|option, code, action, qty, order_type market|limit, price, product, ..."""
        seg = leg["segment"]
        order_type = str(leg.get("order_type", "market")).lower()
        price = num(leg.get("price"))
        if order_type == "limit" and price <= 0:
            raise ApiError(f"{leg_label(leg)}: limit price needed")
        qty = int(num(leg.get("qty")))
        if qty <= 0:
            raise ApiError(f"{leg_label(leg)}: quantity must be > 0")
        args = dict(stock_code=leg["code"], exchange_code="NSE" if seg == "cash" else "NFO",
                    action=leg["action"], order_type=order_type, stoploss="", quantity=str(qty),
                    price=str(round(price, 2)) if order_type == "limit" else "",
                    validity="day", validity_date="", disclosed_quantity="0", user_remark="")
        if seg == "cash":
            args.update(product=leg.get("product") or "margin", expiry_date="", right="", strike_price="")
        else:
            args.update(product="futures" if seg == "future" else "options", expiry_date=iso_expiry(leg["expiry"]),
                        right="others" if seg == "future" else leg["right"],
                        strike_price="0" if seg == "future" else str(int(num(leg["strike"]))))
        if self.dry_run:
            oid = f"DRY{uuid.uuid4().hex[:8].upper()}"
            log.info("DRY RUN %s %s x%d %s %s", leg["action"], leg_label(leg), qty, order_type, args["price"])
            return oid
        self._trading_allowed(f"{leg['action']} {leg_label(leg)}")
        data = self._call(lambda: self.sdk.place_order(**args), f"{leg['action']} {leg_label(leg)}")
        oid = (data or {}).get("order_id")
        if not oid:
            raise ApiError(f"{leg_label(leg)}: no order id in reply {data}")
        log.info("ORDER %s %s x%d %s -> %s", leg["action"], leg_label(leg), qty, order_type, oid)
        return oid

    # -------------------------------------------------------------- margin (strategy panel)
    def margin(self, legs: list[dict]) -> dict:
        """Margin ICICI asks for the F&O legs of a basket (one margin_calculator call). Cash legs are not part of it."""
        fo = [l for l in legs if l.get("segment") in ("future", "option") and int(num(l.get("qty"))) > 0]
        if not fo:
            raise ApiError("no futures / options legs - ICICI's margin calculator covers F&O only")
        payload = []
        for l in fo:
            opt = l["segment"] == "option"
            payload.append({"strike_price": str(int(num(l.get("strike")))) if opt else "0", "quantity": str(int(num(l["qty"]))),
                            "right": l.get("right", "call") if opt else "others", "product": "options" if opt else "futures",
                            "action": l["action"], "price": str(round(num(l.get("price")) or num(l.get("ref_ltp")), 2)),
                            "expiry_date": to_date(l["expiry"]).strftime("%d-%b-%Y"), "stock_code": l["code"],
                            "cover_order_flow": "N", "fresh_order_type": "N", "cover_limit_rate": "0",
                            "cover_sltp_price": "0", "fresh_limit_rate": "0", "open_quantity": "0"})
        data = self._call(lambda: self.sdk.margin_calculator(payload, exchange_code="NFO"), "margin calculator")
        if isinstance(data, list):
            data = data[0] if data else {}
        out = {k: num(v) for k, v in (data or {}).items() if isinstance(v, (int, float, str)) and str(v).replace(".", "", 1).replace("-", "", 1).isdigit()}
        return {"legs": len(fo), "fields": out, "raw": data, "time": now_str()}

    # -------------------------------------------------------------- stock page
    def resolve(self, symbol: str) -> dict:
        symbol = symbol.strip().upper()
        if symbol in ("NIFTY", "NIFTY50"):
            return {"symbol": symbol, "code": "NIFTY", "name": "Nifty 50 index"}
        if symbol == "BANKNIFTY":
            return {"symbol": symbol, "code": "CNXBAN", "name": "Nifty Bank index"}
        if symbol == "FINNIFTY":
            return {"symbol": symbol, "code": "NIFFIN", "name": "Nifty Financial Services index"}
        if self.sdk is None:
            raise ApiError("connect first")
        with self.lock:
            try:
                r = self.sdk.get_names(exchange_code="NSE", stock_code=symbol)
            except Exception as e:  # noqa: BLE001
                raise ApiError(f"lookup {symbol}: {e}") from e
        code = (r or {}).get("isec_stock_code")
        if not code:
            raise ApiError(f"ICICI code for {symbol} not found - type it in yourself")
        return {"symbol": symbol, "code": code, "name": (r or {}).get("company name", "")}

    def _entry(self, code: str) -> dict:
        code = code.upper()
        if code not in self.cache:
            self.cache[code] = read_json(self.cache_dir / f"{code}.json", {}) or {"code": code}
            if self.cache[code].get("day") != dt.date.today().isoformat():      # yesterday's expiry list is stale
                self.cache[code] = {"code": code, "chains": {},
                                    "lot": self.cache[code].get("lot"), "symbol": self.cache[code].get("symbol")}
        e = self.cache[code]
        e.setdefault("chains", {})
        e["day"] = dt.date.today().isoformat()
        return e

    def _save_entry(self, code: str):
        atomic_write(self.cache_dir / f"{code.upper()}.json", self.cache[code.upper()])

    def stock(self, code: str, symbol: str = "", refresh: str = "") -> dict:
        """Cash quote + futures + expiry list; option chains only from the cache (loaded per expiry)."""
        code = code.upper()
        e = self._entry(code)
        if symbol:
            e["symbol"] = symbol.upper()
        if not e.get("lot") and code in INDEX_INFO:
            e["lot"] = INDEX_INFO[code]["lot"]
        if refresh in ("all", "cash") or not e.get("cash"):
            e["cash"] = self._cash(code)
        if refresh in ("all", "futures") or "futures" not in e:
            e["futures"] = self._futures(code)
        if refresh in ("all", "expiries") or not e.get("expiries"):
            e["expiries"] = self._expiries(code, e)
        self._save_entry(code)
        return self._view(e)

    def _view(self, e: dict) -> dict:
        return {k: e.get(k) for k in ("code", "symbol", "lot", "cash", "futures", "expiries")} | {
            "chains": {x: {"time": c.get("time"), "rows": len(c.get("rows", []))} for x, c in e["chains"].items()},
            "step": self._step(e)}

    def set_lot(self, code: str, lot: int):
        e = self._entry(code)
        e["lot"] = int(lot) if lot else None
        self._save_entry(code)

    def _cash(self, code: str) -> dict:
        rows = self._call(lambda: self.sdk.get_quotes(stock_code=code, exchange_code="NSE", expiry_date="",
                                                      product_type="cash", right="", strike_price=""), "cash quote") or []
        if not rows:
            raise ApiError(f"no cash quote for {code} - check the ICICI code")
        r = next((lower_keys(x) for x in rows if str(x.get("exchange_code", "")).upper() == "NSE"), lower_keys(rows[0]))
        return {"ltp": num(r.get("ltp")), "open": num(r.get("open")), "high": num(r.get("high")),
                "low": num(r.get("low")), "prev_close": num(r.get("previous_close")),
                "change_pct": num(r.get("ltp_percent_change")), "bid": num(r.get("best_bid_price")),
                "ask": num(r.get("best_offer_price")), "volume": num(r.get("total_quantity_traded")),
                "time": now_str()}

    def _futures(self, code: str) -> list[dict]:
        try:
            rows = self._call(lambda: self.sdk.get_option_chain_quotes(
                stock_code=code, exchange_code="NFO", expiry_date="", product_type="futures",
                right="", strike_price=""), "futures") or []
        except ApiError as e:
            if "no data" in str(e).lower() or "not found" in str(e).lower():
                return []                                     # no F&O on this stock
            raise
        out = []
        for raw in rows:
            r = lower_keys(raw)
            try:
                exp = to_date(r.get("expiry_date")).isoformat()
            except ValueError:
                continue
            out.append({"expiry": exp, "ltp": num(r.get("ltp")), "bid": num(r.get("best_bid_price")),
                        "ask": num(r.get("best_offer_price")), "oi": num(r.get("open_interest")),
                        "chg_oi": num(r.get("chnge_oi")), "change_pct": num(r.get("ltp_percent_change")),
                        "volume": num(r.get("total_quantity_traded")), "time": now_str()})
        uniq = {f["expiry"]: f for f in out}
        return [uniq[k] for k in sorted(uniq)]

    def _step(self, e: dict) -> float:
        if e["code"] in INDEX_INFO:
            return INDEX_INFO[e["code"]]["step"]
        px = (e.get("cash") or {}).get("ltp") or 0
        for limit, step in ((100, 1), (250, 2.5), (500, 5), (1000, 10), (2500, 20), (5000, 50)):
            if px < limit:
                return step
        return 100

    def _expiries(self, code: str, e: dict) -> list[str]:
        """Monthly expiries come from the futures list. Index weeklies (Nifty) are found by probing the
        next Tuesdays (Monday when Tuesday is a holiday) with a 1-strike option-chain call each."""
        found = {f["expiry"] for f in e.get("futures") or []}
        info = INDEX_INFO.get(code)
        if info and info["weekly"]:
            spot = (e.get("cash") or {}).get("ltp") or 0
            atm = int(round(spot / info["step"]) * info["step"]) if spot else ""
            today = dt.date.today()
            d = today + dt.timedelta(days=(1 - today.weekday()) % 7)          # next Tuesday (or today)
            for _ in range(6):
                for cand in (d, d - dt.timedelta(days=1)):
                    if cand < today or cand.isoformat() in found:
                        if cand.isoformat() in found:
                            break
                        continue
                    if self._expiry_has_options(code, cand, atm):
                        found.add(cand.isoformat())
                        break
                d += dt.timedelta(days=7)
        return sorted(found)

    def _expiry_has_options(self, code, day: dt.date, strike) -> bool:
        try:
            rows = self._call(lambda: self.sdk.get_option_chain_quotes(
                stock_code=code, exchange_code="NFO", expiry_date=iso_expiry(day), product_type="options",
                right="call", strike_price=str(strike)), "probe") or []
            return bool(rows)
        except ApiError:
            return False

    def chain(self, code: str, expiry: str, refresh: bool = False) -> dict:
        code = code.upper()
        e = self._entry(code)
        c = e["chains"].get(expiry)
        if refresh or not c:
            by_strike: dict[float, dict] = {}
            spot = 0.0
            for right in ("call", "put"):
                rows = self._call(lambda: self.sdk.get_option_chain_quotes(
                    stock_code=code, exchange_code="NFO", expiry_date=iso_expiry(expiry), product_type="options",
                    right=right, strike_price=""), f"{right} chain {expiry}") or []
                for raw in rows:
                    r = lower_keys(raw)
                    k = num(r.get("strike_price"))
                    spot = spot or num(r.get("spot_price"))
                    side = "ce" if right == "call" else "pe"
                    by_strike.setdefault(k, {"strike": k})[side] = {
                        "ltp": num(r.get("ltp")), "bid": num(r.get("best_bid_price")),
                        "ask": num(r.get("best_offer_price")), "oi": num(r.get("open_interest")),
                        "chg_oi": num(r.get("chnge_oi")), "volume": num(r.get("total_quantity_traded")),
                        "change_pct": num(r.get("ltp_percent_change"))}
            c = {"time": now_str(), "spot": spot or (e.get("cash") or {}).get("ltp", 0),
                 "rows": [by_strike[k] for k in sorted(by_strike)]}
            e["chains"][expiry] = c
            self._save_entry(code)
        return {"code": code, "expiry": expiry, **c}

    # -------------------------------------------------------------- strategies
    def save_strategies(self):
        atomic_write(self.strategy_file, self.strategies)

    def list_strategies(self) -> list[dict]:
        for s in self.strategies.values():                 # older strategies: stock from the first leg
            if not s.get("underlying") and s.get("legs"):
                s["underlying"] = s["legs"][0].get("code", "")
        newest = sorted(self.strategies.values(), key=lambda s: s.get("created", ""), reverse=True)
        return sorted(newest, key=lambda s: s.get("underlying", ""))      # by stock, newest first within a stock

    def upsert_strategy(self, data: dict) -> dict:
        sid = data.get("id") or f"S{dt.datetime.now():%m%d%H%M%S}{uuid.uuid4().hex[:3]}"
        old = self.strategies.get(sid, {})
        if old.get("placed"):
            raise ApiError("this strategy is already placed - use Modify on its legs, or copy it to a new one")
        legs = []
        for i, l in enumerate(data.get("legs") or []):
            seg = l.get("segment")
            if seg not in ("cash", "future", "option"):
                raise ApiError(f"leg {i + 1}: bad segment {seg!r}")
            leg = {"segment": seg, "code": str(l["code"]).upper(), "action": l.get("action", "buy").lower(),
                   "qty": int(num(l.get("qty"))), "order_type": str(l.get("order_type", "limit")).lower(),
                   "price": round(num(l.get("price")), 2), "product": l.get("product", ""),
                   "expiry": l.get("expiry", ""), "strike": num(l.get("strike")), "right": l.get("right", ""),
                   "ref_ltp": num(l.get("ref_ltp") or l.get("price")), "lot": int(num(l.get("lot"), 1)) or 1}
            if leg["action"] not in ("buy", "sell"):
                raise ApiError(f"leg {i + 1}: action must be buy or sell")
            leg["label"] = leg_label(leg)
            legs.append(leg)
        codes = {l["code"] for l in legs}
        if len(codes) > 1:
            raise ApiError(f"a strategy is for one stock - these legs mix {', '.join(sorted(codes))}")
        underlying = (next(iter(codes)) if codes else str(data.get("underlying") or "")).upper()
        s = {"id": sid, "name": (data.get("name") or "Untitled").strip(), "underlying": underlying,
             "legs": legs, "created": old.get("created") or now_str(), "updated": now_str(), "placed": None}
        self.strategies[sid] = s
        self.save_strategies()
        return s

    def delete_strategy(self, sid: str):
        s = self.strategies.get(sid)
        if s and s.get("placed") and any(l.get("status") in OPEN_STATES for l in s["legs"]):
            raise ApiError("cancel the open orders first")
        self.strategies.pop(sid, None)
        self.save_strategies()

    def copy_strategy(self, sid: str) -> dict:
        s = self.strategies[sid]
        legs = [{k: l.get(k) for k in ("segment", "code", "action", "qty", "order_type", "price", "product",
                                       "expiry", "strike", "right", "ref_ltp", "lot")} for l in s["legs"]]
        return self.upsert_strategy({"name": s["name"] + " (copy)", "underlying": s.get("underlying"), "legs": legs})

    def place_strategy(self, sid: str) -> dict:
        s = self.strategies.get(sid)
        if not s:
            raise ApiError("strategy not found")
        if s.get("placed"):
            raise ApiError("already placed")
        if not s["legs"]:
            raise ApiError("no legs")
        s["placed"] = now_str()
        s["dry_run"] = self.dry_run
        # buys first: hedges are in place before the short legs need margin
        order = sorted(range(len(s["legs"])), key=lambda i: s["legs"][i]["action"] != "buy")
        for i in order:
            leg = s["legs"][i]
            try:
                leg["order_id"] = self.place_leg(leg)
                leg["status"] = "ordered"
                leg["placed_at"] = now_str()
                leg.pop("error", None)
            except ApiError as e:
                leg["status"], leg["error"] = "failed", str(e)
        self.save_strategies()
        return self.strategy_status(sid)

    def strategy_status(self, sid: str) -> dict:
        s = self.strategies.get(sid)
        if not s:
            raise ApiError("strategy not found")
        for leg in s["legs"]:
            oid = leg.get("order_id")
            if not oid or leg.get("status") in DONE_STATES | DEAD_STATES | {"failed"}:
                continue
            if oid.startswith("DRY"):
                leg["status"], leg["avg_price"], leg["filled"] = "dry-run", leg["price"], 0
                continue
            try:
                d = self.order_detail("NSE" if leg["segment"] == "cash" else "NFO", oid)
            except ApiError as e:
                leg["error"] = str(e)
                continue
            leg["status"] = str(d.get("status", "")).strip().lower() or leg.get("status")
            leg["avg_price"] = num(d.get("average_price")) or None
            leg["filled"] = int(num(d.get("quantity")) - num(d.get("pending_quantity"))
                                - num(d.get("cancelled_quantity")))
            leg["broker_price"] = num(d.get("price"))
            leg["broker_type"] = d.get("order_type")
            leg["reason"] = d.get("cancellation_reason") or ""
            leg.pop("error", None)
        s["checked"] = now_str()
        self.save_strategies()
        return s

    def _leg(self, sid: str, n: int) -> tuple[dict, dict]:
        s = self.strategies.get(sid)
        if not s or n < 0 or n >= len(s["legs"]):
            raise ApiError("leg not found")
        return s, s["legs"][n]

    def modify_leg(self, sid: str, n: int, order_type: str, price) -> dict:
        s, leg = self._leg(sid, n)
        if not leg.get("order_id"):
            raise ApiError("leg has no order")
        self.modify_order("NSE" if leg["segment"] == "cash" else "NFO", leg["order_id"], order_type, price)
        leg["order_type"] = order_type
        if order_type == "limit":
            leg["price"] = round(num(price), 2)
        leg["modified_at"] = now_str()
        self.save_strategies()
        return self.strategy_status(sid)

    def cancel_leg(self, sid: str, n: int) -> dict:
        s, leg = self._leg(sid, n)
        if not leg.get("order_id"):
            raise ApiError("leg has no order")
        self.cancel_order("NSE" if leg["segment"] == "cash" else "NFO", leg["order_id"])
        if leg["order_id"].startswith("DRY"):
            leg["status"] = "cancelled"
        self.save_strategies()
        return self.strategy_status(sid)

    def retry_leg(self, sid: str, n: int) -> dict:
        """Re-send a failed / rejected / cancelled leg (with its current order type and price)."""
        s, leg = self._leg(sid, n)
        if leg.get("status") not in DEAD_STATES | {"failed"}:
            raise ApiError("only failed, rejected or cancelled legs can be re-sent")
        try:
            leg["order_id"] = self.place_leg(leg)
            leg["status"], leg["placed_at"] = "ordered", now_str()
            leg.pop("error", None)
        except ApiError as e:
            leg["status"], leg["error"] = "failed", str(e)
        self.save_strategies()
        return self.strategy_status(sid)

    def edit_leg_before_retry(self, sid: str, n: int, order_type: str, price) -> dict:
        s, leg = self._leg(sid, n)
        leg["order_type"] = order_type
        if order_type == "limit":
            leg["price"] = round(num(price), 2)
        self.save_strategies()
        return s
