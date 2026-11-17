"""
Local trade store: trade_analysis.db (SQLite).

Tables
  ic_trade_cash   NSE/BSE trades from ICICI's trade book (one row per order_id)
  ic_trade_fo     NFO trades (options and futures), one row per order_id
  tcode           your trade codes: type, status, notes
                  (each trade row also has its own free-text remark, entered on the Trades tab)
  param           the lists behind the dropdowns (kind = 'tcode_type' or 'tcode_status')
  ltp             last price seen per instrument (from the trade book / positions), for open-leg P&L

Saving rule (per order_id):
  new order_id      -> insert the whole row
  known order_id    -> only brokerage / taxes are filled in, and only where they are still 0
                       (ICICI sends 0 for same-day F&O trades until the contract note is out)
"""
from __future__ import annotations

import datetime as dt
import json
import sqlite3
from pathlib import Path

DEFAULT_TYPES = [
    "long cash", "short cash (intraday)", "long futures", "short futures",
    "long call", "long put", "short call", "short put",
    "long straddle", "short straddle", "long strangle", "short strangle",
    "iron fly", "iron condor", "bull call spread", "bear put spread", "bull put spread", "bear call spread",
    "calendar", "diagonal", "ratio spread", "butterfly",
    "covered call", "protective put", "futures + option hedge", "cash-futures arbitrage", "other",
]
DEFAULT_STATUSES = ["active", "closed"]
OLD_STATUSES = {"open", "partially closed", "closed", "rolled", "watch", "cancelled"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS ic_trade_cash (
    order_id        TEXT PRIMARY KEY,
    trade_date      TEXT NOT NULL,          -- YYYY-MM-DD
    exchange_code   TEXT,
    stock_code      TEXT NOT NULL,
    action          TEXT NOT NULL,          -- buy / sell
    quantity        REAL NOT NULL,
    price           REAL NOT NULL,          -- per share (ICICI sends the total value for cash trades)
    value           REAL NOT NULL,
    brokerage       REAL DEFAULT 0,
    taxes           REAL DEFAULT 0,
    product_type    TEXT,
    order_type      TEXT,
    settlement_code TEXT,
    tcode           TEXT,
    remark          TEXT,                   -- your own note on this trade
    raw             TEXT,
    created_at      TEXT,
    updated_at      TEXT
);
CREATE TABLE IF NOT EXISTS ic_trade_fo (
    order_id        TEXT PRIMARY KEY,
    trade_date      TEXT NOT NULL,
    exchange_code   TEXT,
    stock_code      TEXT NOT NULL,
    product_type    TEXT,                   -- Options / Futures
    expiry_date     TEXT,                   -- YYYY-MM-DD
    strike_price    REAL,
    option_right    TEXT,                   -- call / put / others
    instrument      TEXT,                   -- NIFTY 27OCT 22000 PE
    action          TEXT NOT NULL,
    quantity        REAL NOT NULL,
    price           REAL NOT NULL,
    value           REAL NOT NULL,
    brokerage       REAL DEFAULT 0,
    taxes           REAL DEFAULT 0,
    order_type      TEXT,
    tcode           TEXT,
    remark          TEXT,                   -- your own note on this trade
    raw             TEXT,
    created_at      TEXT,
    updated_at      TEXT
);
CREATE INDEX IF NOT EXISTS ix_cash_tcode ON ic_trade_cash(tcode);
CREATE INDEX IF NOT EXISTS ix_cash_date  ON ic_trade_cash(trade_date);
CREATE INDEX IF NOT EXISTS ix_fo_tcode   ON ic_trade_fo(tcode);
CREATE INDEX IF NOT EXISTS ix_fo_date    ON ic_trade_fo(trade_date);
CREATE TABLE IF NOT EXISTS tcode (
    code        TEXT PRIMARY KEY,
    type        TEXT,
    status      TEXT DEFAULT 'active',
    notes       TEXT,
    created_at  TEXT,
    updated_at  TEXT
);
CREATE TABLE IF NOT EXISTS param (
    kind    TEXT NOT NULL,                  -- tcode_type / tcode_status
    value   TEXT NOT NULL,
    sort    INTEGER DEFAULT 0,
    PRIMARY KEY (kind, value)
);
CREATE TABLE IF NOT EXISTS pending_tag (     -- imported tags whose trade is not saved yet
    segment     TEXT NOT NULL,              -- fo / cash / '' (either)
    order_id    TEXT NOT NULL,
    tcode       TEXT NOT NULL,              -- '' when only a remark is waiting
    remark      TEXT,
    added_at    TEXT,
    PRIMARY KEY (segment, order_id)
);
CREATE TABLE IF NOT EXISTS ltp (
    instrument  TEXT PRIMARY KEY,           -- same key as the trade rows
    price       REAL,
    at          TEXT
);
"""

MON = {m: i for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}


def now() -> str:
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def iso(v) -> str:
    """'22-Oct-2026' / '2026-10-22T..' -> '2026-10-22' ('' if empty)."""
    if not v:
        return ""
    s = str(v).strip()
    if len(s) >= 10 and s[4] == "-":
        return s[:10]
    try:
        return dt.datetime.strptime(s.split(" ")[0], "%d-%b-%Y").date().isoformat()
    except ValueError:
        return s


def num(v) -> float:
    try:
        return float(str(v).replace(",", "")) if v not in (None, "") else 0.0
    except ValueError:
        return 0.0


def fo_label(code, expiry, strike, right) -> str:
    d = dt.date.fromisoformat(expiry) if expiry else None
    exp = d.strftime("%d%b").upper() if d else ""
    r = (right or "").lower()
    if r.startswith("o") or not strike:
        return f"{code} {exp} FUT"
    return f"{code} {exp} {int(strike) if float(strike).is_integer() else strike} {'CE' if r.startswith('c') else 'PE'}"


class TradeDB:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.conn() as c:
            c.executescript(SCHEMA)
            for t in ("ic_trade_fo", "ic_trade_cash", "pending_tag"):     # databases made before remarks existed
                if "remark" not in {r[1] for r in c.execute(f"PRAGMA table_info({t})")}:
                    c.execute(f"ALTER TABLE {t} ADD COLUMN remark TEXT")
            if not c.execute("SELECT 1 FROM param LIMIT 1").fetchone():
                c.executemany("INSERT INTO param(kind, value, sort) VALUES (?,?,?)",
                              [("tcode_type", v, i) for i, v in enumerate(DEFAULT_TYPES)]
                              + [("tcode_status", v, i) for i, v in enumerate(DEFAULT_STATUSES)])
            # earlier version: open / partially closed / ... -> active / closed
            have = {r[0] for r in c.execute("SELECT value FROM param WHERE kind = 'tcode_status'")}
            if have == OLD_STATUSES:
                c.execute("DELETE FROM param WHERE kind = 'tcode_status'")
                c.executemany("INSERT INTO param(kind, value, sort) VALUES ('tcode_status', ?, ?)",
                              [(v, i) for i, v in enumerate(DEFAULT_STATUSES)])
                c.execute("UPDATE tcode SET status = 'active' WHERE status IS NULL OR status <> 'closed'")

    def conn(self) -> sqlite3.Connection:
        c = sqlite3.connect(self.path, timeout=10)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        return c

    # ------------------------------------------------------------------ save from ICICI
    @staticmethod
    def _cash_row(r: dict) -> dict:
        qty = num(r.get("quantity"))
        total = num(r.get("average_cost"))
        # cash trade book: average_cost is the trade VALUE (qty x price); per-share price = value / qty
        price = total / qty if qty else 0.0
        return {"order_id": str(r.get("order_id")), "trade_date": iso(r.get("trade_date")),
                "exchange_code": str(r.get("exchange_code") or "NSE").upper(),
                "stock_code": str(r.get("stock_code") or "").upper(), "action": str(r.get("action") or "").lower(),
                "quantity": qty, "price": round(price, 4), "value": round(total, 2),
                "brokerage": num(r.get("brokerage_amount")), "taxes": num(r.get("total_taxes")),
                "product_type": r.get("product_type") or "", "order_type": r.get("order_type") or "",
                "settlement_code": r.get("settlement_code") or "", "raw": json.dumps(r, default=str)}

    @staticmethod
    def _fo_row(r: dict) -> dict:
        qty, price = num(r.get("quantity")), num(r.get("average_cost"))
        code = str(r.get("stock_code") or "").upper()
        exp, strike = iso(r.get("expiry_date")), num(r.get("strike_price"))
        right = str(r.get("right") or "").lower()
        return {"order_id": str(r.get("order_id")), "trade_date": iso(r.get("trade_date")),
                "exchange_code": str(r.get("exchange_code") or "NFO").upper(), "stock_code": code,
                "product_type": r.get("product_type") or "", "expiry_date": exp, "strike_price": strike,
                "option_right": right, "instrument": fo_label(code, exp, strike, right),
                "action": str(r.get("action") or "").lower(), "quantity": qty, "price": price,
                "value": round(qty * price, 2), "brokerage": num(r.get("brokerage_amount")),
                "taxes": num(r.get("total_taxes")), "order_type": r.get("order_type") or "",
                "raw": json.dumps(r, default=str)}

    def save_trades(self, rows: list[dict], exchange: str) -> dict:
        """rows = ICICI get_trade_list 'Success' list. Returns {inserted, updated, unchanged}."""
        fo = exchange.upper() in ("NFO", "BFO")
        table = "ic_trade_fo" if fo else "ic_trade_cash"
        conv = self._fo_row if fo else self._cash_row
        out = {"inserted": 0, "updated": 0, "unchanged": 0}
        ts = now()
        with self.conn() as c:
            for raw in rows:
                if not raw.get("order_id"):
                    continue
                r = conv(raw)
                old = c.execute(f"SELECT brokerage, taxes FROM {table} WHERE order_id = ?", (r["order_id"],)).fetchone()
                if old is None:
                    r.update(created_at=ts, updated_at=ts)
                    cols = ", ".join(r)
                    c.execute(f"INSERT INTO {table} ({cols}) VALUES ({', '.join('?' * len(r))})", list(r.values()))
                    out["inserted"] += 1
                    seg = "fo" if fo else "cash"
                    pend = c.execute("SELECT tcode, remark, segment FROM pending_tag WHERE order_id = ? AND segment IN (?, '')",
                                     (r["order_id"], seg)).fetchone()
                    if pend:                                # a tag / remark restored from an export before this trade was fetched
                        c.execute(f"UPDATE {table} SET tcode = COALESCE(NULLIF(?, ''), tcode), remark = COALESCE(NULLIF(?, ''), remark) "
                                  "WHERE order_id = ?", (pend["tcode"] or "", pend["remark"] or "", r["order_id"]))
                        c.execute("DELETE FROM pending_tag WHERE order_id = ?", (r["order_id"],))
                        if pend["tcode"]:
                            out["tagged_from_import"] = out.get("tagged_from_import", 0) + 1
                        if pend["remark"]:
                            out["remarks_from_import"] = out.get("remarks_from_import", 0) + 1
                else:
                    sets, vals = [], []
                    for col in ("brokerage", "taxes"):
                        if not old[col] and r[col]:
                            sets.append(f"{col} = ?")
                            vals.append(r[col])
                    if sets:
                        c.execute(f"UPDATE {table} SET {', '.join(sets)}, updated_at = ? WHERE order_id = ?",
                                  vals + [ts, r["order_id"]])
                        out["updated"] += 1
                    else:
                        out["unchanged"] += 1
                # remember the latest price ICICI quoted for this instrument (for open-leg P&L)
                key = r["instrument"] if fo else r["stock_code"]
                if num(raw.get("ltp")):
                    c.execute("INSERT INTO ltp(instrument, price, at) VALUES (?,?,?) "
                              "ON CONFLICT(instrument) DO UPDATE SET price = excluded.price, at = excluded.at",
                              (key, num(raw.get("ltp")), ts))
        return out

    def save_ltps(self, prices: dict[str, float]):
        ts = now()
        with self.conn() as c:
            for k, p in prices.items():
                if p:
                    c.execute("INSERT INTO ltp(instrument, price, at) VALUES (?,?,?) "
                              "ON CONFLICT(instrument) DO UPDATE SET price = excluded.price, at = excluded.at", (k, p, ts))

    # ------------------------------------------------------------------ read trades
    def trades(self, frm: str, to: str, exchange: str = "NFO", tcode: str | None = None,
               untagged: bool = False) -> list[dict]:
        tables = ["ic_trade_fo"] if exchange.upper() == "NFO" else (
            ["ic_trade_cash"] if exchange.upper() in ("NSE", "BSE") else ["ic_trade_fo", "ic_trade_cash"])
        out = []
        with self.conn() as c:
            for t in tables:
                sql, args = f"SELECT * FROM {t} WHERE 1=1", []
                if frm:
                    sql += " AND trade_date >= ?"
                    args.append(frm)
                if to:
                    sql += " AND trade_date <= ?"
                    args.append(to)
                if tcode is not None:
                    sql += " AND tcode = ?"
                    args.append(tcode)
                if untagged:
                    sql += " AND (tcode IS NULL OR tcode = '')"
                for r in c.execute(sql, args):
                    d = dict(r)
                    d.pop("raw", None)
                    d["segment"] = "fo" if t == "ic_trade_fo" else "cash"
                    d["right"] = d.pop("option_right", "")
                    d.setdefault("instrument", d["stock_code"])
                    if t == "ic_trade_cash":
                        d["instrument"] = d["stock_code"]
                    out.append(d)
        out.sort(key=lambda d: (d["trade_date"], d["order_id"]))
        return out

    def assign(self, segment_ids: list[tuple[str, str]], code: str | None) -> int:
        """segment_ids: [('fo'|'cash', order_id)]. code '' / None removes the tag.
        The tcode must already exist (create it first) - typed case does not matter."""
        code = (code or "").strip() or None
        ts = now()
        n = 0
        with self.conn() as c:
            if code:
                row = c.execute("SELECT code FROM tcode WHERE LOWER(code) = LOWER(?)", (code,)).fetchone()
                if not row:
                    raise ValueError(f"tcode {code} does not exist - create it first (New tcode)")
                code = row["code"]
            for seg, oid in segment_ids:
                t = "ic_trade_fo" if seg == "fo" else "ic_trade_cash"
                n += c.execute(f"UPDATE {t} SET tcode = ?, updated_at = ? WHERE order_id = ?", (code, ts, oid)).rowcount
        self.backup()
        return n

    def set_remark(self, segment: str, order_id: str, remark: str | None) -> str | None:
        """Save your remark on one trade ('' / None clears it). Returns the saved text."""
        remark = " ".join(str(remark or "").split()) or None           # one line, no stray spaces
        if remark and len(remark) > 1000:
            raise ValueError("remark is too long (max 1000 characters)")
        t = "ic_trade_fo" if segment == "fo" else "ic_trade_cash"
        with self.conn() as c:
            if not c.execute(f"UPDATE {t} SET remark = ?, updated_at = ? WHERE order_id = ?",
                             (remark, now(), str(order_id))).rowcount:
                raise ValueError(f"trade {order_id} is not saved")
        self.backup()
        return remark

    # ------------------------------------------------------------------ tcodes
    @staticmethod
    def clean_code(code: str) -> str:
        return "-".join(str(code or "").lower().split())          # tcodes are stored in lower case

    def unique_code(self, c, base: str) -> str:
        """base free -> base; taken -> base-2, base-3 ...; empty -> t001, t002 ... (compared ignoring case)"""
        taken = {r[0].lower() for r in c.execute("SELECT code FROM tcode")}
        if not base:
            n = 1
            while f"t{n:03d}" in taken:
                n += 1
            return f"t{n:03d}"
        if base.lower() not in taken:
            return base
        n = 2
        while f"{base}-{n}".lower() in taken:
            n += 1
        return f"{base}-{n}"

    def create_tcode(self, code: str, type_: str | None = None, status: str | None = None,
                     notes: str | None = None) -> dict:
        """Always creates a new tcode; if the name is taken a serial is added. Returns the row + asked."""
        base = self.clean_code(code)
        ts = now()
        with self.conn() as c:
            final = self.unique_code(c, base)
            c.execute("INSERT INTO tcode(code, type, status, notes, created_at, updated_at) VALUES (?,?,?,?,?,?)",
                      (final, type_ or None, status or "active", notes or None, ts, ts))
            row = dict(c.execute("SELECT * FROM tcode WHERE code = ?", (final,)).fetchone())
        self.backup()
        return {**row, "asked": base, "changed": final != base}

    def upsert_tcode(self, code: str, type_: str | None = None, status: str | None = None,
                     notes: str | None = None, new_code: str | None = None) -> dict:
        code = code.strip()
        if not code:
            raise ValueError("tcode is empty")
        ts = now()
        with self.conn() as c:
            row = c.execute("SELECT code FROM tcode WHERE LOWER(code) = LOWER(?)", (code,)).fetchone()
            if not row:
                raise ValueError(f"tcode {code} does not exist")
            code = row["code"]
            c.execute("UPDATE tcode SET type = COALESCE(?, type), status = COALESCE(?, status), "
                      "notes = COALESCE(?, notes), updated_at = ? WHERE code = ?", (type_, status, notes, ts, code))
            if new_code and self.clean_code(new_code) and self.clean_code(new_code) != code:
                nc = self.clean_code(new_code)
                if c.execute("SELECT 1 FROM tcode WHERE LOWER(code) = ? AND code <> ?", (nc, code)).fetchone():
                    raise ValueError(f"tcode {nc} already exists")
                c.execute("UPDATE tcode SET code = ? WHERE code = ?", (nc, code))
                for t in ("ic_trade_fo", "ic_trade_cash"):
                    c.execute(f"UPDATE {t} SET tcode = ? WHERE tcode = ?", (nc, code))
                code = nc
            out = dict(c.execute("SELECT * FROM tcode WHERE code = ?", (code,)).fetchone())
        self.backup()
        return out

    def lowercase_all(self) -> dict:
        """Turn every tcode (and every trade's tag) into lower case. Codes that differ only in case
        (e.g. NIFTY-1 and nifty-1) are merged: trades move to one row, notes are combined."""
        ts = now()
        renamed, merged = [], []
        with self.conn() as c:
            rows = [dict(r) for r in c.execute("SELECT * FROM tcode ORDER BY created_at, code")]
            groups: dict[str, list[dict]] = {}
            for r in rows:
                groups.setdefault(r["code"].lower(), []).append(r)
            for low, grp in groups.items():
                # keep the row that is already lower case, else the oldest; fold the others into it
                keep = next((r for r in grp if r["code"] == low), grp[0])
                notes = [keep.get("notes")] if keep.get("notes") else []
                type_ = keep.get("type")
                for r in grp:
                    if r is keep:
                        continue
                    if r.get("notes"):
                        notes.append(r["notes"])
                    type_ = type_ or r.get("type")
                    c.execute("DELETE FROM tcode WHERE code = ?", (r["code"],))
                    merged.append((r["code"], low))
                if keep["code"] != low:
                    c.execute("UPDATE tcode SET code = ? WHERE code = ?", (low, keep["code"]))
                    renamed.append((keep["code"], low))
                if len(grp) > 1 or keep["code"] != low:
                    c.execute("UPDATE tcode SET type = ?, notes = ?, updated_at = ? WHERE code = ?",
                              (type_, " | ".join(notes) or None, ts, low))
            n_trades = 0
            for t in ("ic_trade_fo", "ic_trade_cash"):
                n_trades += c.execute(f"UPDATE {t} SET tcode = LOWER(tcode), updated_at = ? "
                                      f"WHERE tcode IS NOT NULL AND tcode <> LOWER(tcode)", (ts,)).rowcount
        self.backup()
        return {"renamed": renamed, "merged": merged, "trades_updated": n_trades}

    def delete_tcode(self, code: str):
        self.backup(tag="before-delete")
        with self.conn() as c:
            for t in ("ic_trade_fo", "ic_trade_cash"):
                c.execute(f"UPDATE {t} SET tcode = NULL WHERE tcode = ?", (code,))
            c.execute("DELETE FROM tcode WHERE code = ?", (code,))
        self.backup()

    # ------------------------------------------------------------------ export / import of the tcode mapping
    def export_mapping(self) -> dict:
        """Everything needed to rebuild the tags: the tcode list + (segment, order_id, tcode) per tagged trade."""
        with self.conn() as c:
            tcodes = [dict(r) for r in c.execute("SELECT code, type, status, notes, created_at FROM tcode ORDER BY code")]
            trades = []
            for t, seg in (("ic_trade_fo", "fo"), ("ic_trade_cash", "cash")):
                inst = "instrument" if seg == "fo" else "stock_code"
                for r in c.execute(f"SELECT order_id, tcode, remark, trade_date, {inst} AS instrument, action, quantity, price "
                                   f"FROM {t} WHERE (tcode IS NOT NULL AND tcode <> '') OR (remark IS NOT NULL AND remark <> '') "
                                   "ORDER BY trade_date, order_id"):
                    trades.append({"segment": seg, **dict(r)})
            pending = [dict(r) for r in c.execute("SELECT segment, order_id, tcode, remark FROM pending_tag")]
        return {"format": "breeze-terminal tcode mapping", "version": 1, "exported_at": now(),
                "tcodes": tcodes, "trades": trades, "pending": pending}

    def import_mapping(self, mapping: dict, overwrite: bool = False) -> dict:
        """mapping = {"tcodes": [...], "trades": [{segment?, order_id, tcode}]}. Missing tcodes are created.
        Trades not saved yet are kept in pending_tag and tagged when they are fetched."""
        self.backup(tag="before-import")
        ts = now()
        res = {"tcodes_created": 0, "tagged": 0, "same": 0, "conflicts": 0, "overwritten": 0, "pending": 0, "bad_rows": 0,
               "remarks": 0, "remark_conflicts": 0}
        conflicts = []
        with self.conn() as c:
            existing = {r[0].lower(): r[0] for r in c.execute("SELECT code FROM tcode")}
            meta = {self.clean_code(t.get("code")): t for t in mapping.get("tcodes") or [] if t.get("code")}
            def ensure(code: str) -> str:
                key = self.clean_code(code)
                if key in existing:
                    return existing[key]
                m = meta.get(key, {})
                c.execute("INSERT INTO tcode(code, type, status, notes, created_at, updated_at) VALUES (?,?,?,?,?,?)",
                          (key, m.get("type") or None, m.get("status") or "active", m.get("notes") or None,
                           m.get("created_at") or ts, ts))
                existing[key] = key
                res["tcodes_created"] += 1
                return key
            for code in meta:                                   # tcodes with no trades yet are restored too
                ensure(code)
            for row in mapping.get("trades") or []:
                oid, code = str(row.get("order_id") or "").strip(), str(row.get("tcode") or "").strip()
                remark = " ".join(str(row.get("remark") or "").split())
                if not oid or not (code or remark):
                    res["bad_rows"] += 1
                    continue
                code = ensure(code) if code else ''
                seg = str(row.get("segment") or "").lower()
                seg = "fo" if seg in ("fo", "nfo", "f&o") else ("cash" if seg in ("cash", "nse", "equity") else "")
                tables = {"fo": ["ic_trade_fo"], "cash": ["ic_trade_cash"]}.get(seg, ["ic_trade_fo", "ic_trade_cash"])
                hit = None
                for t in tables:
                    r = c.execute(f"SELECT tcode, remark FROM {t} WHERE order_id = ?", (oid,)).fetchone()
                    if r is not None:
                        hit = (t, r["tcode"], r["remark"])
                        break
                if hit is None:
                    c.execute("INSERT INTO pending_tag(segment, order_id, tcode, remark, added_at) VALUES (?,?,?,?,?) "
                              "ON CONFLICT(segment, order_id) DO UPDATE SET tcode = COALESCE(NULLIF(excluded.tcode, ''), tcode), "
                              "remark = COALESCE(NULLIF(excluded.remark, ''), remark)", (seg, oid, code, remark or None, ts))
                    res["pending"] += 1
                    continue
                t, cur, cur_rm = hit
                if remark and remark != (cur_rm or ""):
                    if cur_rm and not overwrite:
                        res["remark_conflicts"] += 1
                    else:
                        c.execute(f"UPDATE {t} SET remark = ?, updated_at = ? WHERE order_id = ?", (remark, ts, oid))
                        res["remarks"] += 1
                if not code:
                    continue
                if (cur or "").lower() == code.lower():
                    res["same"] += 1
                elif cur and not overwrite:
                    res["conflicts"] += 1
                    conflicts.append({"order_id": oid, "saved": cur, "file": code})
                else:
                    c.execute(f"UPDATE {t} SET tcode = ?, updated_at = ? WHERE order_id = ?", (code, ts, oid))
                    res["overwritten" if cur else "tagged"] += 1
        self.backup()
        return {**res, "conflict_list": conflicts[:50]}

    # file formats ----------------------------------------------------------
    EXPORT_COLS = ["order_id", "segment", "tcode", "trade_date", "instrument", "action", "quantity", "price",
                   "tcode_type", "tcode_status", "tcode_notes", "remark"]

    def export_text(self, fmt: str) -> tuple[str, str, str]:
        """-> (text, mimetype, file extension)."""
        m = self.export_mapping()
        info = {t["code"]: t for t in m["tcodes"]}
        rows = [{**t, "tcode_type": info.get(t["tcode"], {}).get("type") or "",
                 "tcode_status": info.get(t["tcode"], {}).get("status") or "",
                 "tcode_notes": info.get(t["tcode"], {}).get("notes") or ""} for t in m["trades"]]
        rows += [{"order_id": p["order_id"], "segment": p["segment"], "tcode": p["tcode"], "remark": p.get("remark") or "",
                  "instrument": "(not fetched yet)"} for p in m["pending"]]
        if fmt == "json":
            return json.dumps(m, indent=1), "application/json", "json"
        if fmt == "txt":
            lines = [f"# Breeze terminal tcode mapping, exported {m['exported_at']}",
                     "# order_id<TAB>tcode<TAB>segment<TAB>trade_date<TAB>instrument<TAB>remark  - import reads columns 1-3 and 6",
                     *[f"# tcode {t['code']}\ttype={t.get('type') or ''}\tstatus={t.get('status') or ''}\tnotes={t.get('notes') or ''}"
                       for t in m["tcodes"]]]
            lines += [f"{r['order_id']}\t{r.get('tcode') or ''}\t{r.get('segment', '')}\t{r.get('trade_date', '')}\t{r.get('instrument', '')}"
                      f"\t{' '.join(str(r.get('remark') or '').split())}" for r in rows]
            return "\n".join(lines) + "\n", "text/plain", "txt"
        import csv
        import io
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=self.EXPORT_COLS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
        for t in m["tcodes"]:                                  # tcodes without trades: one row each, no order id
            if not any(r["tcode"] == t["code"] for r in rows):
                w.writerow({"tcode": t["code"], "tcode_type": t.get("type") or "", "tcode_status": t.get("status") or "",
                            "tcode_notes": t.get("notes") or ""})
        return buf.getvalue(), "text/csv", "csv"

    @staticmethod
    def parse_mapping(text: str, filename: str = "") -> dict:
        """Read a file made by export_text (json / csv / txt) - or any csv with order_id + tcode columns."""
        text = text.lstrip("\ufeff")
        name = filename.lower()
        st = text.lstrip()
        if name.endswith(".json") or st.startswith(("{", "[")):
            d = json.loads(text)
            if isinstance(d, list):
                d = {"trades": d}
            return {"tcodes": d.get("tcodes") or [], "trades": (d.get("trades") or []) + (d.get("pending") or [])}
        if name.endswith(".txt") or st.startswith("#"):
            tcodes, trades = [], []
            for line in text.splitlines():
                if line.startswith("# tcode "):
                    parts = line[8:].split("\t")
                    kv = dict(p.split("=", 1) for p in parts[1:] if "=" in p)
                    tcodes.append({"code": parts[0].strip(), "type": kv.get("type") or None,
                                   "status": kv.get("status") or None, "notes": kv.get("notes") or None})
                    continue
                if not line.strip() or line.startswith("#"):
                    continue
                parts = [p.strip() for p in (line.split("\t") if "\t" in line else line.replace(",", " ").split())]
                if len(parts) >= 2:
                    trades.append({"order_id": parts[0], "tcode": parts[1], "segment": parts[2] if len(parts) > 2 else "",
                                   "remark": parts[5] if len(parts) > 5 and "\t" in line else ""})
            return {"tcodes": tcodes, "trades": trades}
        import csv
        import io
        rows = list(csv.DictReader(io.StringIO(text)))
        if rows and not {"order_id", "tcode"} <= {k.strip().lower() for k in rows[0].keys() if k}:
            raise ValueError("the CSV needs order_id and tcode columns")
        norm = [{(k or "").strip().lower(): (v or "").strip() for k, v in r.items()} for r in rows]
        tcodes = {}
        for r in norm:
            if r.get("tcode"):
                tcodes.setdefault(r["tcode"], {"code": r["tcode"], "type": r.get("tcode_type") or None,
                                               "status": r.get("tcode_status") or None, "notes": r.get("tcode_notes") or None})
        return {"tcodes": list(tcodes.values()), "trades": [r for r in norm if r.get("order_id")]}

    def backup(self, tag: str = "") -> Path | None:
        """Write the mapping to backups/: tcode_mapping_latest.json (always) and one file per day.
        Never raises - a failed backup must not break tagging."""
        try:
            d = self.path.parent / "backups"
            d.mkdir(parents=True, exist_ok=True)
            data = json.dumps(self.export_mapping(), indent=1)
            (d / "tcode_mapping_latest.json").write_text(data, encoding="utf-8")
            name = f"tcode_mapping_{dt.date.today():%Y%m%d}{'_' + tag if tag else ''}.json"
            (d / name).write_text(data, encoding="utf-8")
            return d / name
        except Exception:  # noqa: BLE001
            return None

    def _ltps(self, c) -> dict[str, tuple[float, str]]:
        return {r["instrument"]: (r["price"], r["at"]) for r in c.execute("SELECT * FROM ltp")}

    @staticmethod
    def legs(trades: list[dict], ltps: dict) -> list[dict]:
        """Per instrument: bought / sold qty and value, open qty, realised and open (marked-to-LTP) P&L."""
        by: dict[str, dict] = {}
        for t in trades:
            k = t["instrument"]
            g = by.setdefault(k, {"instrument": k, "segment": t["segment"], "expiry_date": t.get("expiry_date") or "",
                                  "buy_qty": 0.0, "buy_value": 0.0, "sell_qty": 0.0, "sell_value": 0.0,
                                  "charges": 0.0, "trades": 0, "first": t["trade_date"], "last": t["trade_date"]})
            side = "buy" if t["action"].startswith("b") else "sell"
            g[f"{side}_qty"] += t["quantity"]
            g[f"{side}_value"] += t["value"]
            g["charges"] += (t["brokerage"] or 0) + (t["taxes"] or 0)
            g["trades"] += 1
            g["last"] = max(g["last"], t["trade_date"])
            g["first"] = min(g["first"], t["trade_date"])
        today = dt.date.today().isoformat()
        out = []
        for g in by.values():
            bq, sq = g["buy_qty"], g["sell_qty"]
            ab = g["buy_value"] / bq if bq else 0.0
            as_ = g["sell_value"] / sq if sq else 0.0
            matched = min(bq, sq)
            realised = matched * (as_ - ab)
            open_qty = bq - sq                           # + long, - short
            ltp, at = ltps.get(g["instrument"], (None, None))
            open_avg = ab if open_qty > 0 else as_
            unreal = open_qty * ((ltp or 0) - open_avg) if open_qty and ltp is not None else 0.0
            expired = bool(g["expiry_date"]) and g["expiry_date"] < today
            r2 = lambda x: round(x, 2) + 0.0                # + 0.0 turns -0.0 into 0.0
            g.update(avg_buy=r2(ab), avg_sell=r2(as_), open_qty=open_qty, ltp=ltp, ltp_at=at,
                     realised=r2(realised), unrealised=r2(unreal), charges=r2(g["charges"]),
                     gross=r2(realised + unreal), net=r2(realised + unreal - g["charges"]),
                     expired=expired, no_ltp=bool(open_qty) and ltp is None)
            out.append(g)
        out.sort(key=lambda g: (g["segment"], g["expiry_date"], g["instrument"]))
        return out

    def tcodes(self) -> list[dict]:
        with self.conn() as c:
            codes = {r["code"]: dict(r) for r in c.execute("SELECT * FROM tcode")}
            ltps = self._ltps(c)
        all_trades = [t for t in self.trades("", "", "ALL") if t.get("tcode")]
        grouped: dict[str, list] = {}
        for t in all_trades:
            grouped.setdefault(t["tcode"], []).append(t)
            codes.setdefault(t["tcode"], {"code": t["tcode"], "type": None, "status": "active", "notes": None})
        out = []
        for code, info in codes.items():
            tr = grouped.get(code, [])
            legs = self.legs(tr, ltps)
            s = lambda k: round(sum(l[k] for l in legs), 2)
            out.append({**info, "trades": len(tr), "legs": len(legs),
                        "open_legs": sum(1 for l in legs if l["open_qty"]),
                        "symbols": ", ".join(sorted({t["stock_code"] for t in tr})),
                        "first": min((t["trade_date"] for t in tr), default=""),
                        "last": max((t["trade_date"] for t in tr), default=""),
                        "buy_value": s("buy_value"), "sell_value": s("sell_value"), "charges": s("charges"),
                        "realised": s("realised"), "unrealised": s("unrealised"), "gross": s("gross"), "net": s("net"),
                        "no_ltp": any(l["no_ltp"] for l in legs)})
        out.sort(key=lambda d: (d["last"] or "", d["code"]), reverse=True)
        return out

    def tcode_detail(self, code: str) -> dict:
        with self.conn() as c:
            info = c.execute("SELECT * FROM tcode WHERE code = ?", (code,)).fetchone()
            ltps = self._ltps(c)
        trades = self.trades("", "", "ALL", tcode=code)
        return {"tcode": dict(info) if info else {"code": code}, "trades": trades, "legs": self.legs(trades, ltps)}

    def suggest_code(self, symbol: str, day: str | None = None) -> str:
        day = (day or dt.date.today().isoformat()).replace("-", "")[2:]
        base = f"{(symbol or 't').lower()}-{day}"
        with self.conn() as c:
            have = {r["code"] for r in c.execute("SELECT code FROM tcode WHERE code LIKE ?", (base + "%",))}
        i = 1
        while f"{base}-{i}" in have:
            i += 1
        return f"{base}-{i}"

    # ------------------------------------------------------------------ params
    def params(self) -> dict:
        with self.conn() as c:
            rows = c.execute("SELECT kind, value FROM param ORDER BY kind, sort, value").fetchall()
        out = {"tcode_type": [], "tcode_status": []}
        for r in rows:
            out.setdefault(r["kind"], []).append(r["value"])
        return out

    def add_param(self, kind: str, value: str):
        value = value.strip()
        if kind not in ("tcode_type", "tcode_status") or not value:
            raise ValueError("kind must be tcode_type or tcode_status, value not empty")
        with self.conn() as c:
            n = c.execute("SELECT COALESCE(MAX(sort), 0) + 1 FROM param WHERE kind = ?", (kind,)).fetchone()[0]
            c.execute("INSERT OR IGNORE INTO param(kind, value, sort) VALUES (?,?,?)", (kind, value, n))

    def delete_param(self, kind: str, value: str):
        with self.conn() as c:
            c.execute("DELETE FROM param WHERE kind = ? AND value = ?", (kind, value))
