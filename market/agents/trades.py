"""Sync trades from all brokers (ICICI Direct, Dhan, Zerodha) into the tradeall table.

    market trades --broker dhan --segment fno --from 2026-10-01 --to 2026-10-22
    market trades dhan fno 2026-10-01 2026-10-22        (same, positional)
    market trades                                       all brokers, all segments, last 7 days
    market trades zerodha --file tradebook.csv          import a Zerodha Console tradebook (history)

New trades are inserted. A trade that is already in tradeall keeps everything except the
brokerage / tax columns, which are refreshed (an empty value never overwrites a stored one).

Keys come from environment variables (real environment first, then market/.env):
    ICICI Direct  BREEZE_API_KEY, BREEZE_API_SECRET, BREEZE_SESSION_TOKEN (daily)
    Dhan          DHAN_CLIENT_ID, DHAN_ACCESS_TOKEN
    Zerodha       KITE_API_KEY, KITE_ACCESS_TOKEN (daily; if not set, the session from `market login` is used)

Zerodha's API only returns TODAY's trades. For earlier days download the tradebook CSV from
Zerodha Console (Reports > Tradebook) and import it with --file.
"""
import json
import logging
import os
import re
import time
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path

import pandas as pd

import settings
from db import conn as db

log = logging.getLogger("trades")

BROKERS = ("ICICI", "DHAN", "ZERODHA")
BROKER_ALIASES = {"icici": "ICICI", "icicidirect": "ICICI", "breeze": "ICICI", "ic": "ICICI",
                  "dhan": "DHAN", "zerodha": "ZERODHA", "kite": "ZERODHA", "all": "ALL"}
SEGMENTS = ("EQUITY", "FNO", "CURRENCY", "COMMODITY")
SEGMENT_ALIASES = {"equity": "EQUITY", "eq": "EQUITY", "cash": "EQUITY", "fno": "FNO", "fo": "FNO", "f&o": "FNO",
                   "derivatives": "FNO", "currency": "CURRENCY", "cds": "CURRENCY", "commodity": "COMMODITY",
                   "mcx": "COMMODITY", "all": "ALL"}
EXCHANGE_SEGMENT = {"NSE": "EQUITY", "BSE": "EQUITY", "NFO": "FNO", "BFO": "FNO",
                    "CDS": "CURRENCY", "BCD": "CURRENCY", "MCX": "COMMODITY"}

COLS = ["broker", "account", "segment", "exchange", "trade_date", "trade_time", "order_id", "trade_id",
        "symbol", "trading_symbol", "isin", "instrument", "expiry", "strike", "side", "qty", "price",
        "trade_value", "product", "order_type", "brokerage", "stt", "exch_charges", "sebi_fee", "gst",
        "stamp_duty", "taxes_total", "total_charges", "source", "raw_json"]
CHARGE_COLS = ["brokerage", "stt", "exch_charges", "sebi_fee", "gst", "stamp_duty", "taxes_total", "total_charges"]


class BrokerError(Exception):
    """Login / key / API problem for one broker; the other brokers still run."""


# ---------------------------------------------------------------- small helpers
def _env(*keys, required=True, broker=""):
    vals = [os.environ.get(k, "").strip() for k in keys]
    missing = [k for k, v in zip(keys, vals) if not v]
    if missing and required:
        raise BrokerError(f"{broker}: set {', '.join(missing)} in the environment or market/.env")
    return vals


def _text(v):
    if v is None:
        return None
    s = str(v).strip()
    return None if s == "" or s.upper() in ("NA", "N/A", "NONE", "NULL", "NAN") else s


def _num(v):
    s = _text(v)
    if s is None:
        return None
    try:
        return Decimal(s.replace(",", ""))
    except (InvalidOperation, ValueError):
        return None


def _when(v):
    """datetime from the many formats brokers use; None when empty or a 1970 placeholder."""
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    if isinstance(v, datetime):
        d = v
    elif isinstance(v, date):
        d = datetime(v.year, v.month, v.day)
    else:
        s = _text(v)
        if s is None:
            return None
        s = s.replace("Z", "")
        d = None
        try:
            d = datetime.fromisoformat(s)
        except ValueError:
            for f in ("%d-%b-%Y %H:%M:%S", "%d-%b-%Y", "%d-%b-%y", "%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M:%S",
                      "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y"):
                try:
                    d = datetime.strptime(s, f)
                    break
                except ValueError:
                    pass
        if d is None:
            raise ValueError(f"unknown date format: {v!r}")
    d = d.replace(tzinfo=None)
    return None if d.year <= 1971 else d


def _day(v):
    d = _when(v)
    return d.date() if d else None


def _strike(v):
    n = _num(v)
    return None if n is None or n == 0 else n


def _side(v):
    s = (_text(v) or "").upper()
    return "BUY" if s.startswith("B") else "SELL" if s.startswith("S") else s


def _total(r):
    parts = [r[c] for c in ("brokerage", "stt", "exch_charges", "sebi_fee", "gst", "stamp_duty", "taxes_total")
             if r.get(c) is not None]
    return sum(parts, Decimal(0)) if parts else None


def _parse_contract(tsym):
    """Split an F&O trading symbol into (underlying, instrument). NIFTY26OCT25500CE -> (NIFTY, CE)."""
    s = (tsym or "").upper().replace(" ", "")
    m = re.match(r"^(.*?)(\d{2}(?:[A-Z]{3}|[1-9OND]\d{2}))(FUT|\d+(?:\.\d+)?(CE|PE))$", s)
    if not m:
        return s, None
    return m.group(1), ("FUT" if m.group(3) == "FUT" else m.group(4))


def make_row(**kw):
    r = {c: None for c in COLS}
    r.update(kw)
    r["account"] = r["account"] or ""
    r["trade_id"] = r["trade_id"] or ""
    r["exchange"] = (r["exchange"] or "").upper()
    r["segment"] = r["segment"] or EXCHANGE_SEGMENT.get(r["exchange"], "EQUITY")
    if r["trade_date"] is None and r["trade_time"] is not None:
        r["trade_date"] = r["trade_time"].date()
    if r["qty"] is not None and r["price"] is not None:
        r["trade_value"] = (r["qty"] * r["price"]).quantize(Decimal("0.01"))
    if r["total_charges"] is None:
        r["total_charges"] = _total(r)
    if not isinstance(r["raw_json"], (str, type(None))):
        r["raw_json"] = json.dumps(r["raw_json"], default=str)
    return r


def _dates(start, end, step):
    d = start
    while d <= end:
        e = min(d + timedelta(days=step - 1), end)
        yield d, e
        d = e + timedelta(days=1)


# ---------------------------------------------------------------- ICICI Direct (Breeze)
ICICI_EXCHANGES = {"EQUITY": ["NSE", "BSE"], "FNO": ["NFO", "BFO"]}


def fetch_icici(segments, start, end):
    key, secret, token = _env("BREEZE_API_KEY", "BREEZE_API_SECRET", "BREEZE_SESSION_TOKEN", broker="ICICI")
    try:
        from breeze_connect import BreezeConnect
    except ImportError as e:
        raise BrokerError("ICICI: breeze-connect not installed - python -m pip install breeze-connect") from e
    b = BreezeConnect(api_key=key)
    try:
        b.generate_session(api_secret=secret, session_token=token)
    except Exception as e:
        raise BrokerError(f"ICICI: login failed ({e}). BREEZE_SESSION_TOKEN is valid for one day - "
                          "log in at https://api.icicidirect.com/apiuser/login and use the new apisession") from e
    if len(segments) == 1 and segments[0] not in ICICI_EXCHANGES:      # only warn when asked for explicitly
        log.warning("ICICI: %s trades are not supported here - skipped", segments[0])
    rows, errors = [], []
    exchanges = [x for s in segments for x in ICICI_EXCHANGES.get(s, [])]
    for ex in exchanges:
        for d0, d1 in _dates(start, end, 30):
            r = b.get_trade_list(from_date=f"{d0:%Y-%m-%d}T06:00:00.000Z", to_date=f"{d1:%Y-%m-%d}T06:00:00.000Z",
                                 exchange_code=ex, product_type="", action="", stock_code="")
            if not isinstance(r, dict):
                errors.append(f"{ex} {d0}: unexpected response {r!r}"[:200])
                continue
            if r.get("Status") != 200:
                err = str(r.get("Error") or "")
                if "no data" not in err.lower():
                    errors.append(f"{ex} {d0:%d-%b}..{d1:%d-%b}: {err}"[:200])
                continue
            for x in r.get("Success") or []:
                rows.append(_icici_row(x, ex))
            time.sleep(0.2)
    return rows, errors


def _icici_row(x, ex):
    exch = (_text(x.get("exchange_code")) or ex).upper()
    seg = EXCHANGE_SEGMENT.get(exch, "EQUITY")
    right = (_text(x.get("right")) or "").upper()
    inst = "EQ" if seg == "EQUITY" else "CE" if right.startswith("C") else "PE" if right.startswith("P") else "FUT"
    sym = _text(x.get("stock_code")) or ""
    expiry, strike = _day(x.get("expiry_date")), _strike(x.get("strike_price"))
    tsym = sym if inst == "EQ" else " ".join(str(p) for p in (sym, expiry and f"{expiry:%d-%b-%Y}",
                                                                strike if inst != "FUT" else None, inst) if p)
    return make_row(
        broker="ICICI", account=_text(x.get("client_id")), exchange=exch, segment=seg,
        trade_date=_day(x.get("trade_date")), order_id=_text(x.get("order_id")), trade_id="",
        symbol=sym, trading_symbol=tsym, instrument=inst, expiry=expiry, strike=strike,
        side=_side(x.get("action")), qty=_num(x.get("quantity")), price=_num(x.get("average_cost")),
        product=_text(x.get("product_type")), order_type=_text(x.get("order_type")),
        brokerage=_num(x.get("brokerage_amount")), taxes_total=_num(x.get("total_taxes")),
        source="API", raw_json=x)


# ---------------------------------------------------------------- Dhan
DHAN_URL = "https://api.dhan.co/v2/trades/{f}/{t}/{p}"
DHAN_SEGMENT = {"NSE_EQ": ("NSE", "EQUITY"), "BSE_EQ": ("BSE", "EQUITY"), "NSE_FNO": ("NFO", "FNO"),
                "BSE_FNO": ("BFO", "FNO"), "NSE_CURRENCY": ("CDS", "CURRENCY"), "BSE_CURRENCY": ("BCD", "CURRENCY"),
                "MCX_COMM": ("MCX", "COMMODITY")}


def fetch_dhan(segments, start, end):
    import requests
    client_id, token = _env("DHAN_CLIENT_ID", "DHAN_ACCESS_TOKEN", broker="DHAN")
    headers = {"access-token": token, "client-id": client_id, "Accept": "application/json"}
    rows, page = [], 0
    while page < 500:
        resp = requests.get(DHAN_URL.format(f=f"{start:%Y-%m-%d}", t=f"{end:%Y-%m-%d}", p=page),
                            headers=headers, timeout=30)
        if resp.status_code in (401, 403):
            raise BrokerError(f"DHAN: access refused ({resp.status_code}) - DHAN_ACCESS_TOKEN expired or wrong: "
                              f"{resp.text[:200]}")
        if resp.status_code != 200:
            raise BrokerError(f"DHAN: trade history failed ({resp.status_code}): {resp.text[:300]}")
        data = resp.json()
        if isinstance(data, dict):
            if data.get("status") not in (None, "success"):
                raise BrokerError(f"DHAN: {data.get('remarks') or data}"[:300])
            data = data.get("data") or []
        if not data:
            break
        rows.extend(_dhan_row(x) for x in data)
        page += 1
        time.sleep(0.2)
    return [r for r in rows if r["segment"] in segments], []


def _dhan_row(x):
    exch, seg = DHAN_SEGMENT.get(_text(x.get("exchangeSegment")) or "", ("", None))
    opt = (_text(x.get("drvOptionType")) or "").upper()
    inst = "EQ" if seg == "EQUITY" else "CE" if opt.startswith("C") else "PE" if opt.startswith("P") else "FUT"
    tsym = _text(x.get("tradingSymbol")) or _text(x.get("customSymbol")) or ""
    when = _when(x.get("exchangeTime")) or _when(x.get("createTime"))
    gst = _num(x.get("serviceTax"))
    return make_row(
        broker="DHAN", account=_text(x.get("dhanClientId")), exchange=exch, segment=seg,
        trade_time=when, order_id=_text(x.get("orderId")), trade_id=_text(x.get("exchangeTradeId")),
        symbol=re.split(r"[-\s]", tsym)[0] if tsym else "",
        trading_symbol=tsym if seg == "EQUITY" else (_text(x.get("customSymbol")) or tsym),
        isin=_text(x.get("isin")), instrument=inst, expiry=_day(x.get("drvExpiryDate")),
        strike=_strike(x.get("drvStrikePrice")), side=_side(x.get("transactionType")),
        qty=_num(x.get("tradedQuantity")), price=_num(x.get("tradedPrice")),
        product=_text(x.get("productType")), order_type=_text(x.get("orderType")),
        brokerage=_num(x.get("brokerageCharges")), stt=_num(x.get("stt")),
        exch_charges=_num(x.get("exchangeTransactionCharges")), sebi_fee=_num(x.get("sebiTax")),
        gst=gst, stamp_duty=_num(x.get("stampDuty")), source="API", raw_json=x)


# ---------------------------------------------------------------- Zerodha
def _kite():
    try:
        from kiteconnect import KiteConnect
    except ImportError as e:
        raise BrokerError("ZERODHA: kiteconnect not installed - python -m pip install kiteconnect") from e
    (api_key,) = _env("KITE_API_KEY", broker="ZERODHA")
    token = os.environ.get("KITE_ACCESS_TOKEN", "").strip()
    user = os.environ.get("KITE_USER_ID", "").strip()
    if not token and settings.KITE_TOKEN_FILE.exists():
        saved = json.loads(settings.KITE_TOKEN_FILE.read_text(encoding="utf-8"))
        token, user = saved.get("access_token", ""), user or saved.get("user_id") or ""
    if not token:
        raise BrokerError("ZERODHA: set KITE_ACCESS_TOKEN or run  market login")
    k = KiteConnect(api_key=api_key)
    k.set_access_token(token)
    try:
        user = user or k.profile().get("user_id", "")
    except Exception as e:
        raise BrokerError(f"ZERODHA: session expired ({e}) - run  market login  or refresh KITE_ACCESS_TOKEN") from e
    return k, user


def fetch_zerodha(segments, start, end):
    today = date.today()
    if end < today:
        log.warning("ZERODHA: the API only returns today's trades - for %s..%s import the Console tradebook "
                    "with --file", start, end)
        return [], []
    k, user = _kite()
    trades = k.trades() or []
    if not trades:
        return [], []
    # contract details (expiry, strike, CE/PE) for F&O rows
    contracts = {}
    for ex in sorted({t["exchange"] for t in trades if t["exchange"] not in ("NSE", "BSE")}):
        try:
            for i in k.instruments(ex):
                contracts[(ex, i["tradingsymbol"])] = i
        except Exception as e:
            log.warning("ZERODHA: instrument list for %s not loaded: %s", ex, e)
    rows = []
    for t in trades:
        ex = t["exchange"]
        info = contracts.get((ex, t["tradingsymbol"]), {})
        seg = EXCHANGE_SEGMENT.get(ex, "EQUITY")
        if seg == "EQUITY":
            under, inst = t["tradingsymbol"], "EQ"
        else:
            under, inst = _parse_contract(t["tradingsymbol"])
            under = info.get("name") or under
            inst = info.get("instrument_type") or inst or "FUT"
        rows.append(make_row(
            broker="ZERODHA", account=user, exchange=ex, segment=seg,
            trade_time=_when(t.get("exchange_timestamp") or t.get("fill_timestamp")),
            order_id=str(t["order_id"]), trade_id=str(t["trade_id"]), symbol=under,
            trading_symbol=t["tradingsymbol"], instrument=inst, expiry=_day(info.get("expiry")),
            strike=_strike(info.get("strike")) if inst in ("CE", "PE") else None,
            side=_side(t["transaction_type"]), qty=_num(t["quantity"]), price=_num(t["average_price"]),
            product=t.get("product"), order_type=None, source="API", raw_json=t))
    _zerodha_charges(k, rows)
    return [r for r in rows if r["segment"] in segments], []


def _zerodha_charges(k, rows):
    """Brokerage and taxes per order from Kite's virtual contract note, split across the order's fills by qty."""
    if not hasattr(k, "get_virtual_contract_note"):
        log.warning("ZERODHA: kiteconnect too old for charges (needs 5.x) - charges left empty")
        return
    try:
        orders = {str(o["order_id"]): o for o in k.orders()}
    except Exception as e:
        log.warning("ZERODHA: order list not loaded, charges left empty: %s", e)
        return
    by_order = {}
    for r in rows:
        by_order.setdefault(r["order_id"], []).append(r)
    params, ids = [], []
    for oid, fills in by_order.items():
        o = orders.get(oid)
        if not o:
            continue
        qty = sum(f["qty"] for f in fills)
        avg = sum(f["qty"] * f["price"] for f in fills) / qty
        params.append({"order_id": oid, "exchange": o["exchange"], "tradingsymbol": o["tradingsymbol"],
                       "transaction_type": o["transaction_type"], "variety": o["variety"], "product": o["product"],
                       "order_type": o["order_type"], "quantity": float(qty), "average_price": float(avg)})
        ids.append(oid)
        for f in fills:
            f["order_type"] = o.get("order_type")
    if not params:
        return
    try:
        notes = k.get_virtual_contract_note(params)
    except Exception as e:
        log.warning("ZERODHA: charges not available: %s", e)
        return
    for oid, note in zip(ids, notes):
        c = note.get("charges") or {}
        fills = by_order[oid]
        qty = sum(f["qty"] for f in fills)
        parts = {"brokerage": c.get("brokerage"), "stt": c.get("transaction_tax"),
                 "exch_charges": c.get("exchange_turnover_charge"), "sebi_fee": c.get("sebi_turnover_charge"),
                 "gst": (c.get("gst") or {}).get("total"), "stamp_duty": c.get("stamp_duty")}
        for f in fills:
            share = f["qty"] / qty
            for col, v in parts.items():
                f[col] = None if v is None else (Decimal(str(v)) * share).quantize(Decimal("0.01"))
            f["total_charges"] = _total(f)


def read_zerodha_csv(path, segments, start, end):
    """Zerodha Console tradebook CSV (Reports > Tradebook)."""
    df = pd.read_csv(path, dtype=str).fillna("")
    df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]
    need = {"symbol", "trade_date", "exchange", "trade_type", "quantity", "price", "trade_id", "order_id"}
    if not need <= set(df.columns):
        raise BrokerError(f"ZERODHA: {Path(path).name} is not a Console tradebook - missing "
                          f"{', '.join(sorted(need - set(df.columns)))}")
    user = os.environ.get("KITE_USER_ID", "")
    if not user and settings.KITE_TOKEN_FILE.exists():
        user = json.loads(settings.KITE_TOKEN_FILE.read_text(encoding="utf-8")).get("user_id") or ""
    seg_map = {"EQ": "EQUITY", "FO": "FNO", "CDS": "CURRENCY", "COM": "COMMODITY", "MCX": "COMMODITY"}
    rows = []
    for x in df.to_dict("records"):
        seg = seg_map.get(x.get("segment", "").upper(), EXCHANGE_SEGMENT.get(x["exchange"].upper(), "EQUITY"))
        ex = x["exchange"].upper()
        if seg == "FNO":
            ex = {"NSE": "NFO", "BSE": "BFO"}.get(ex, ex)
        elif seg == "CURRENCY":
            ex = {"NSE": "CDS", "BSE": "BCD"}.get(ex, ex)
        if seg == "EQUITY":
            under, inst, strike = x["symbol"], "EQ", None
        else:
            under, inst = _parse_contract(x["symbol"])
            inst = inst or "FUT"
            m = re.match(r"^.*?\d{2}(?:[A-Z]{3}|[1-9OND]\d{2})(\d+(?:\.\d+)?)(?:CE|PE)$", x["symbol"].upper())
            strike = _strike(m.group(1)) if m else None
        rows.append(make_row(
            broker="ZERODHA", account=user, exchange=ex, segment=seg,
            trade_date=_day(x["trade_date"]), trade_time=_when(x.get("order_execution_time")),
            order_id=x["order_id"], trade_id=x["trade_id"], symbol=under, trading_symbol=x["symbol"],
            isin=_text(x.get("isin")), instrument=inst, expiry=_day(x.get("expiry_date")), strike=strike,
            side=_side(x["trade_type"]), qty=_num(x["quantity"]), price=_num(x["price"]),
            product=None, source="CSV", raw_json=x))
    return [r for r in rows if r["segment"] in segments and start <= r["trade_date"] <= end], []


FETCHERS = {"ICICI": fetch_icici, "DHAN": fetch_dhan, "ZERODHA": fetch_zerodha}


# ---------------------------------------------------------------- database
def ensure_table():
    """Create tradeall (and job_log) from db/schema.sql if missing, so init-db is not required first."""
    text = re.sub(r"--[^\n]*", "", db.SCHEMA_FILE.read_text(encoding="utf-8"))
    stmts = [s for s in text.split(";") if re.search(r"CREATE TABLE IF NOT EXISTS (tradeall|job_log)\b", s)]
    with db.cursor() as cur:
        for ddl in stmts:
            cur.execute(ddl)


UPSERT = (f"INSERT INTO tradeall ({', '.join(COLS)}) VALUES ({', '.join(['%s'] * len(COLS))}) "
          "ON DUPLICATE KEY UPDATE "
          + ", ".join(f"{c} = COALESCE(VALUES({c}), {c})" for c in CHARGE_COLS))


def save(rows):
    """Insert new trades; for existing ones refresh only the charge columns.
    Returns (new, existing, charges_changed)."""
    if not rows:
        return 0, 0, 0
    uniq = {}
    for r in rows:
        if not r["order_id"] or r["trade_date"] is None or r["qty"] is None or r["price"] is None:
            log.warning("skipped incomplete %s row: order %s", r["broker"], r["order_id"])
            continue
        uniq[(r["broker"], r["exchange"], r["order_id"], r["trade_id"])] = r
    rows = list(uniq.values())
    brokers = {r["broker"] for r in rows}
    d0 = min(r["trade_date"] for r in rows) - timedelta(days=3)
    d1 = max(r["trade_date"] for r in rows) + timedelta(days=3)
    with db.cursor() as cur:
        cur.execute(f"""SELECT broker, exchange, order_id, trade_id FROM tradeall
                        WHERE broker IN ({', '.join(['%s'] * len(brokers))}) AND trade_date BETWEEN %s AND %s""",
                    (*brokers, d0, d1))
        have = set(cur.fetchall())
        existing = sum(1 for k in uniq if k in have)
        values = [tuple(r[c] for c in COLS) for r in rows]
        affected = 0
        for i in range(0, len(values), 500):
            cur.executemany(UPSERT, values[i:i + 500])
            affected += max(cur.rowcount, 0)
    new = len(rows) - existing
    # MySQL/MariaDB count 1 per inserted row and 2 per existing row whose values changed
    changed = max(0, min(existing, (affected - new) // 2))
    return new, existing, changed


# ---------------------------------------------------------------- command
def parse_date(v, label):
    for f in ("%Y-%m-%d", "%d-%m-%Y", "%d-%b-%y", "%d-%b-%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(str(v).strip().title(), f).date()
        except ValueError:
            pass
    raise ValueError(f"can't read {label} date '{v}' - use 2026-10-01, 01-10-2026 or 01-Oct-26")


def cli(args, broker=None, segment=None, date_from=None, date_to=None, file=None):
    """market trades [BROKER] [SEGMENT] [FROM [TO]] - positional words or the --broker/--segment/--from/--to options."""
    dates = []
    for a in args:
        k = a.lower()
        if k in BROKER_ALIASES and not broker:
            broker = k
        elif k in SEGMENT_ALIASES and not segment:
            segment = k
        else:
            dates.append(a)
    if len(dates) > 2:
        raise ValueError(f"unexpected arguments: {' '.join(dates[2:])}")
    date_from = date_from or (dates[0] if dates else None)
    date_to = date_to or (dates[1] if len(dates) > 1 else None)
    end = parse_date(date_to, "to") if date_to else date.today()
    start = parse_date(date_from, "from") if date_from else end - timedelta(days=7)
    if start > end:
        raise ValueError(f"from {start} is after to {end}")
    b = BROKER_ALIASES.get((broker or "all").lower())
    s = SEGMENT_ALIASES.get((segment or "all").lower())
    if b is None:
        raise ValueError(f"unknown broker '{broker}' - use icicidirect, dhan, zerodha or all")
    if s is None:
        raise ValueError(f"unknown segment '{segment}' - use equity, fno, currency, commodity or all")
    if file and b not in ("ZERODHA", "ALL"):
        raise ValueError("--file is for the Zerodha Console tradebook - use with --broker zerodha")
    return sync(list(BROKERS) if b == "ALL" else [b], list(SEGMENTS) if s == "ALL" else [s], start, end,
                file=file)


def sync(brokers, segments, start, end, file=None):
    ensure_table()
    with db.cursor() as cur:
        cur.execute("INSERT INTO job_log (job, started_at, status) VALUES ('trades', NOW(), 'RUNNING')")
        job_id = cur.lastrowid
    print(f"Trade sync {start:%d-%b-%Y} .. {end:%d-%b-%Y} | brokers: {', '.join(brokers)} | "
          f"segments: {', '.join(segments)}")
    results, notes, failed = [], [], 0
    for b in brokers:
        t0 = time.time()
        try:
            if b == "ZERODHA" and file:
                rows, errors = read_zerodha_csv(file, segments, start, end)
            else:
                rows, errors = FETCHERS[b](segments, start, end)
            new, existing, changed = save(rows)
            by_seg = pd.Series([r["segment"] for r in rows]).value_counts().to_dict() if rows else {}
            results.append((b, len(rows), new, existing, changed, by_seg, time.time() - t0, ""))
            for e in errors:
                print(f"  {b} warning: {e}")
            notes.append(f"{b} {len(rows)} rows, {new} new, {existing} existing, {changed} charges changed"
                         + (f", {len(errors)} warnings" if errors else ""))
        except BrokerError as e:
            failed += 1
            msg = str(e).removeprefix(f"{b}: ")
            results.append((b, 0, 0, 0, 0, {}, time.time() - t0, f"FAILED: {msg}"))
            notes.append(f"{b} FAILED: {msg}")
        except Exception as e:                       # keep going with the other brokers
            failed += 1
            log.exception("%s trade sync failed", b)
            results.append((b, 0, 0, 0, 0, {}, time.time() - t0, f"FAILED: {type(e).__name__}: {e}"))
            notes.append(f"{b} FAILED: {type(e).__name__}: {e}")

    print(f"\n  {'Broker':<8} {'Fetched':>8} {'New':>6} {'Existing':>9} {'Charges chg':>12}  Segments / message")
    for b, n, new, ex, chg, segs, secs, err in results:
        detail = err or (", ".join(f"{k} {v}" for k, v in sorted(segs.items())) or "no trades in range")
        print(f"  {b:<8} {n:>8} {new:>6} {ex:>9} {chg:>12}  {detail}" + ("" if err else f"  ({secs:.1f}s)"))
    print("\n  New = inserted. Existing = already in tradeall: only the brokerage / tax columns are refreshed,"
          "\n  and 'Charges chg' of them had different charges this time.")
    with db.cursor() as cur:
        cur.execute("""UPDATE job_log SET finished_at=NOW(), status=%s, items_ok=%s, items_fail=%s, note=%s
                       WHERE id=%s""",
                    ("OK" if not failed else "PARTIAL" if failed < len(brokers) else "ERROR",
                     sum(r[2] + r[3] for r in results), failed, "; ".join(notes)[:1000], job_id))
    return 0 if not failed else 1
