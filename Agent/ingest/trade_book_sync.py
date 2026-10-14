"""Fetch ICICIdirect trade-book records and upsert them into stockdata.ic_all_trade.

Run from the rcPro.in environment so srv_ic_breeze and srv_mysql are importable:
    python Agent/agent_daily.py 2025-09-01 2026-09-10
"""

# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------

import argparse
import os
import sys
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

import srv_config as ac
import srv_ic_breeze as ic
import srv_mysql as db

# srv_dhan imports its sibling module dhan_col_map by module name, so expose
# the Dhan package directory before importing it.
sys.path.insert(0, os.path.join(ac.libs_path, "dhan"))
from srv_dhan import DhanTradeAPI

INSERT_SQL = """
INSERT INTO stockdata.ic_all_trade (
    broker, bktype, trade_date, ic_sym, act, qty, avg, brk, prd, exg,
    order_id, seg, ltp, total_taxes, order_type, expdt, `right`, stk
) VALUES (
    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
    %s, %s, %s, %s, %s, %s, %s, %s
)
ON DUPLICATE KEY UPDATE
    bktype = VALUES(bktype), trade_date = VALUES(trade_date),
    ic_sym = VALUES(ic_sym), act = VALUES(act), qty = VALUES(qty),
    avg = VALUES(avg), brk = VALUES(brk), prd = VALUES(prd),
    seg = VALUES(seg), ltp = VALUES(ltp), total_taxes = VALUES(total_taxes),
    order_type = VALUES(order_type), expdt = VALUES(expdt),
    `right` = VALUES(`right`), stk = VALUES(stk), updated_at = CURRENT_TIMESTAMP
"""


def _text(value):
    return None if value is None or str(value).strip() == "" else str(value).strip()


def _decimal(value):
    if value is None or str(value).strip() == "":
        return None
    try:
        return Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        return None


def _date(value):
    if not value:
        return None
    if isinstance(value, (date, datetime)):
        return value.date() if isinstance(value, datetime) else value
    for fmt in ("%d-%b-%Y", "%Y-%m-%d", "%d-%b-%y"):
        try:
            return datetime.strptime(str(value).strip(), fmt).date()
        except ValueError:
            pass
    raise ValueError(f"Unsupported API date: {value!r}")


def _record_values(row, exchange):
    return (
        "ICICIDIRECT",
        _text(row.get("book_type")),
        _date(row.get("trade_date")),
        _text(row.get("stock_code")),
        _text(row.get("action")),
        _decimal(row.get("quantity")),
        _decimal(row.get("average_cost")),
        _decimal(row.get("brokerage_amount")),
        _text(row.get("product_type")),
        _text(row.get("exchange_code") or exchange),
        _text(row.get("order_id")),
        _text(row.get("segment")),
        _decimal(row.get("ltp")),
        _decimal(row.get("total_taxes")),
        _text(row.get("order_type")),
        _date(row.get("expiry_date")),
        _text(row.get("right")),
        _decimal(row.get("strike_price")),
    )


def fetch_trade_records(from_date, to_date, exchanges):
    """Fetch raw API rows. API errors fail the run instead of looking like an empty day."""
    records = []
    for exchange in exchanges:
        response = ic.getTradeBook(from_date, to_date, exchange)
        if not isinstance(response, dict) or response.get("Status") != 200:
            raise RuntimeError(
                f"Trade-book fetch failed for {exchange}: "
                f"{response.get('Error') if isinstance(response, dict) else response}"
            )
        records.extend(
            (row, exchange) for row in (response.get("Success") or [])
            if isinstance(row, dict)
        )
    return records


def save_trade_records(records):
    """Save records atomically; reruns update matching broker/exchange/order rows."""
    values = []
    for row, exchange in records:
        order_id = _text(row.get("order_id"))
        if not order_id:
            raise ValueError(f"Trade row has no order_id: {row!r}")
        values.append(_record_values(row, exchange))
    if not values:
        return 0

    conn = db.get_mysql_conn()
    cursor = conn.cursor()
    try:
        cursor.executemany(INSERT_SQL, values)
        conn.commit()
        return len(values)
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


def get_ic_trade(from_date, to_date, exchanges=None):
    """Fetch ICICIdirect trades and save them to stockdata.ic_all_trade."""
    selected_exchanges = exchanges or ["BSE", "NSE", "NFO"]
    records = fetch_trade_records(from_date, to_date, selected_exchanges)
    saved = save_trade_records(records)
    print(f"IC trade-book: fetched {len(records)} rows, saved {saved} rows.")
    return saved

DHAN_COLUMNS = (
    "cid", "oid", "eoid", "exchangeTradeId", "side", "seg", "prd",
    "otype", "customSymbol", "sec_id", "tradedQuantity", "tradedPrice",
    "isin", "instrument", "sebiTax", "stt", "brokerageCharges",
    "serviceTax", "exchangeTransactionCharges", "stampDuty", "created_at",
    "updated_at", "exch_time", "expiry", "opt_type", "strike",
)


def _dhan_datetime(value):
    value = _text(value)
    if value is None or value.upper() in {"NA", "N/A", "NONE", "NULL"}:
        return None
    value = value.replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(value).replace(tzinfo=None)
    except ValueError:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%m/%d/%Y", "%d-%b-%Y"):
            try:
                return datetime.strptime(value, fmt)
            except ValueError:
                pass
    raise ValueError(f"Unsupported Dhan datetime: {value!r}")


def _dhan_date(value):
    parsed = _dhan_datetime(value)
    # Dhan uses 1970-01-01 as a placeholder for non-derivative trades.
    if parsed is None or parsed.date() == date(1970, 1, 1):
        return None
    return parsed.date()


def _dhan_row_values(row):
    return (
        _text(row.get("cid")), _text(row.get("oid")), _text(row.get("eoid")),
        _text(row.get("exchangeTradeId")), _text(row.get("side")),
        _text(row.get("seg")), _text(row.get("prd")), _text(row.get("otype")),
        _text(row.get("customSymbol")), _text(row.get("sec_id")),
        _decimal(row.get("tradedQuantity")), _decimal(row.get("tradedPrice")),
        _text(row.get("isin")), _text(row.get("instrument")),
        _decimal(row.get("sebiTax")), _decimal(row.get("stt")),
        _decimal(row.get("brokerageCharges")), _decimal(row.get("serviceTax")),
        _decimal(row.get("exchangeTransactionCharges")), _decimal(row.get("stampDuty")),
        _dhan_datetime(row.get("created_at")), _dhan_datetime(row.get("updated_at")),
        _dhan_datetime(row.get("exch_time")), _dhan_date(row.get("expiry")),
        _text(row.get("opt_type")), _decimal(row.get("strike")),
    )


def save_dhan_trade_records(records):
    """Insert Dhan fills once, using the fill fields as a duplicate check."""
    columns = ", ".join(f"`{name}`" for name in DHAN_COLUMNS)
    placeholders = ", ".join(["%s"] * len(DHAN_COLUMNS))
    identity = ("cid", "oid", "exchangeTradeId", "exch_time", "sec_id",
                "side", "tradedQuantity", "tradedPrice")
    where = " AND ".join(f"`{name}` <=> %s" for name in identity)
    sql = (
        f"INSERT INTO stockdata.dhan_all_trade ({columns}) "
        f"SELECT {placeholders} FROM DUAL WHERE NOT EXISTS ("
        f"SELECT 1 FROM stockdata.dhan_all_trade WHERE {where} LIMIT 1)"
    )

    conn = db.get_mysql_conn()
    cursor = conn.cursor()
    saved = 0
    try:
        for row in records:
            values = _dhan_row_values(row)
            identity_values = tuple(values[DHAN_COLUMNS.index(name)] for name in identity)
            cursor.execute(sql, values + identity_values)
            saved += max(cursor.rowcount, 0)
        conn.commit()
        return saved
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


def get_dhan_trade(from_date, to_date):
    """Fetch Dhan's paginated trade history and save it to dhan_all_trade."""
    dhan = DhanTradeAPI()
    print("Fetching Dhan trades:", datetime.now())
    response = dhan.get_all_trades(from_date, to_date, start_page=0)
    if not isinstance(response, dict) or response.get("status") != "success":
        raise RuntimeError(
            "Dhan trade fetch failed: "
            f"{response.get('remarks') if isinstance(response, dict) else response}"
        )
    frame = dhan.dict2df(response)
    records = frame.to_dict(orient="records")
    saved = save_dhan_trade_records(records)
    print(f"Dhan trade-book: fetched {len(records)} rows, saved {saved} new rows.")
    return saved


def main():
    #get_ic_trade("2026-06-01", date.today().isoformat())
    #get_dhan_trade("2026-06-01", date.today().isoformat())
    pass

if __name__ == "__main__":
    main()

