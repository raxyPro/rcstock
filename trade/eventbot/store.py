"""
Event bot - shared store (SQLite) used by the bot process and by the terminal's Events tab.

    %LOCALAPPDATA%\\autotrade\\terminal\\accounts\\<account>\\eventbot.db   - one bot per ICICI account (ic-rax, rc-llp ...)

Tables
    settings   key / value: check_min, sltp_sec, max_long, max_short, kill_profit, kill_loss, eod_time
    rules      symbol -> condition -> trade, with SL / target; state armed | fired | off
    trades     every trade the bot opened (paper or live), open or closed
    events     what the bot did, newest last
    status     the running bot's heartbeat (pid, mode, beat, message, day P&L, killed)
    control    requests from the terminal: stop, kill (close everything now), close:<trade id>, wake
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sqlite3
from pathlib import Path

DATA_DIR = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "autotrade" / "terminal"

DEFAULTS = {"check_min": "5", "sltp_sec": "30", "max_long": "1", "max_short": "1",
            "kill_profit": "", "kill_loss": "", "eod_time": "15:15"}

RULE_COLS = ["enabled", "sym", "cond_type", "cond_op", "tf", "period", "level", "inst", "side", "opt_right", "opt_expiry",
             "strike_ofs", "fut_expiry", "lots", "qty", "product", "sltp_on", "sl", "sl_unit", "tgt", "tgt_unit", "carry", "note"]


def db_path(demo: bool = False, account: str = "") -> Path:
    """Each account has its own bot: ...\\terminal\\accounts\\<account>\\eventbot.db (demo: ...\\terminal\\demo\\accounts\\demo)."""
    base = DATA_DIR / "demo" if demo else DATA_DIR
    if not account:
        return base / "eventbot.db"                                   # before accounts existed
    import re
    return base / "accounts" / (re.sub(r"[^A-Za-z0-9_.-]+", "_", account.strip()) or "default") / "eventbot.db"


def now_s() -> str:
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class Store:
    def __init__(self, demo: bool = False, path: Path | None = None, account: str = ""):
        self.path = Path(path) if path else db_path(demo, account)
        self.account = account
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.conn() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS settings (k TEXT PRIMARY KEY, v TEXT);
            CREATE TABLE IF NOT EXISTS status   (k TEXT PRIMARY KEY, v TEXT);
            CREATE TABLE IF NOT EXISTS control  (k TEXT PRIMARY KEY, v TEXT);
            CREATE TABLE IF NOT EXISTS rules (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                enabled INTEGER NOT NULL DEFAULT 1,
                sym TEXT NOT NULL,                       -- ICICI code: NIFTY, STABAN ...
                cond_type TEXT NOT NULL,                 -- sma | price
                cond_op TEXT NOT NULL,                   -- cross_above | cross_below | above | below (price: cross_* only)
                tf TEXT DEFAULT '15m',                   -- sma: 5m | 15m | 30m | 1d
                period INTEGER DEFAULT 50,               -- sma period
                level REAL,                              -- price level
                inst TEXT NOT NULL,                      -- option | future | cash
                side TEXT NOT NULL,                      -- buy | sell
                opt_right TEXT DEFAULT 'CE',             -- CE | PE
                opt_expiry TEXT DEFAULT 'week',          -- week | next_week | month
                strike_ofs INTEGER DEFAULT 0,            -- 0 = ATM, +1 = one strike higher, -1 = one lower
                fut_expiry TEXT DEFAULT 'month',         -- month | next_month
                lots INTEGER DEFAULT 1,                  -- option / future lots
                qty INTEGER DEFAULT 1,                   -- cash shares
                product TEXT DEFAULT '',                 -- cash: margin (intraday) | cash (delivery)
                sltp_on TEXT DEFAULT 'instrument',       -- instrument | underlying
                sl REAL, sl_unit TEXT DEFAULT 'pct',     -- pct | pts
                tgt REAL, tgt_unit TEXT DEFAULT 'pct',
                carry TEXT DEFAULT 'intraday',           -- intraday (closed at eod_time) | carry
                note TEXT DEFAULT '',
                state TEXT DEFAULT 'armed',              -- armed | fired | off
                fired_at TEXT, last_px REAL, last_check TEXT, last_info TEXT,
                created TEXT, updated TEXT);
            CREATE TABLE IF NOT EXISTS trades (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                rule_id INTEGER, mode TEXT, sym TEXT, label TEXT, leg TEXT, direction TEXT, side TEXT, qty INTEGER,
                opened_at TEXT, entry_px REAL, entry_under REAL, order_in TEXT,
                sltp_on TEXT, sl_px REAL, tgt_px REAL, carry TEXT,
                last_px REAL, last_under REAL, last_at TEXT,
                status TEXT DEFAULT 'open', exit_px REAL, exit_at TEXT, exit_reason TEXT, order_out TEXT, pl REAL);
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT, level TEXT, rule_id INTEGER, trade_id INTEGER, msg TEXT);
            """)

    def conn(self) -> sqlite3.Connection:
        c = sqlite3.connect(self.path, timeout=10)
        c.row_factory = sqlite3.Row
        return c

    # ------------------------------------------------------------ key / value tables
    def _kv(self, table: str) -> dict:
        with self.conn() as c:
            return {r["k"]: r["v"] for r in c.execute(f"SELECT k, v FROM {table}")}

    def _set(self, table: str, k: str, v) -> None:
        with self.conn() as c:
            if v is None:
                c.execute(f"DELETE FROM {table} WHERE k = ?", (k,))
            else:
                c.execute(f"INSERT INTO {table} (k, v) VALUES (?, ?) ON CONFLICT(k) DO UPDATE SET v = excluded.v", (k, str(v)))

    def settings(self) -> dict:
        return {**DEFAULTS, **self._kv("settings")}

    def save_settings(self, d: dict) -> dict:
        for k in DEFAULTS:
            if k in d:
                self._set("settings", k, "" if d[k] is None else str(d[k]).strip())
        return self.settings()

    def status(self) -> dict:
        return self._kv("status")

    def set_status(self, **kw) -> None:
        for k, v in kw.items():
            self._set("status", k, v)

    def control(self) -> dict:
        return self._kv("control")

    def request(self, k: str, v="1") -> None:
        self._set("control", k, v)

    def take(self, k: str):
        """Read and clear one control request."""
        v = self._kv("control").get(k)
        if v is not None:
            self._set("control", k, None)
        return v

    # ------------------------------------------------------------ rules
    def rules(self) -> list[dict]:
        with self.conn() as c:
            return [dict(r) for r in c.execute("SELECT * FROM rules ORDER BY id")]

    def rule(self, rid: int) -> dict | None:
        with self.conn() as c:
            r = c.execute("SELECT * FROM rules WHERE id = ?", (rid,)).fetchone()
        return dict(r) if r else None

    def save_rule(self, d: dict) -> dict:
        vals = {k: d.get(k) for k in RULE_COLS if k in d}
        rid = int(d.get("id") or 0)
        with self.conn() as c:
            if rid:
                sets = ", ".join(f"{k} = ?" for k in vals)
                c.execute(f"UPDATE rules SET {sets}, updated = ? WHERE id = ?", [*vals.values(), now_s(), rid])
            else:
                cols = ", ".join(vals)
                cur = c.execute(f"INSERT INTO rules ({cols}, state, created, updated) VALUES ({', '.join('?' * len(vals))}, 'armed', ?, ?)",
                                [*vals.values(), now_s(), now_s()])
                rid = cur.lastrowid
        return self.rule(rid)

    def update_rule(self, rid: int, **kw) -> None:
        if not kw:
            return
        with self.conn() as c:
            c.execute(f"UPDATE rules SET {', '.join(f'{k} = ?' for k in kw)} WHERE id = ?", [*kw.values(), rid])

    def delete_rule(self, rid: int) -> None:
        with self.conn() as c:
            c.execute("DELETE FROM rules WHERE id = ?", (rid,))

    # ------------------------------------------------------------ trades
    def trades(self, open_only: bool = False, day: str | None = None, limit: int = 200) -> list[dict]:
        w, p = [], []
        if open_only:
            w.append("status = 'open'")
        if day:
            w.append("(status = 'open' OR substr(opened_at, 1, 10) = ? OR substr(exit_at, 1, 10) = ?)")
            p += [day, day]
        sql = "SELECT * FROM trades" + (" WHERE " + " AND ".join(w) if w else "") + " ORDER BY id DESC LIMIT ?"
        with self.conn() as c:
            return [dict(r) for r in c.execute(sql, [*p, limit])]

    def trade(self, tid: int) -> dict | None:
        with self.conn() as c:
            r = c.execute("SELECT * FROM trades WHERE id = ?", (tid,)).fetchone()
        return dict(r) if r else None

    def add_trade(self, **kw) -> int:
        if isinstance(kw.get("leg"), dict):
            kw["leg"] = json.dumps(kw["leg"])
        with self.conn() as c:
            cur = c.execute(f"INSERT INTO trades ({', '.join(kw)}) VALUES ({', '.join('?' * len(kw))})", list(kw.values()))
            return cur.lastrowid

    def update_trade(self, tid: int, **kw) -> None:
        with self.conn() as c:
            c.execute(f"UPDATE trades SET {', '.join(f'{k} = ?' for k in kw)} WHERE id = ?", [*kw.values(), tid])

    def day_pl(self, day: str) -> tuple[float, float]:
        """(realised today, open P&L) of the bot's trades."""
        with self.conn() as c:
            real = c.execute("SELECT COALESCE(SUM(pl), 0) FROM trades WHERE status = 'closed' AND substr(exit_at, 1, 10) = ?",
                             (day,)).fetchone()[0]
            opn = c.execute("SELECT COALESCE(SUM(pl), 0) FROM trades WHERE status = 'open'").fetchone()[0]
        return float(real or 0), float(opn or 0)

    # ------------------------------------------------------------ events
    def event(self, msg: str, level: str = "info", rule_id: int | None = None, trade_id: int | None = None) -> None:
        with self.conn() as c:
            c.execute("INSERT INTO events (at, level, rule_id, trade_id, msg) VALUES (?, ?, ?, ?, ?)",
                      (now_s(), level, rule_id, trade_id, msg[:1000]))

    def events(self, after: int = 0, limit: int = 200) -> list[dict]:
        with self.conn() as c:
            rows = c.execute("SELECT * FROM events WHERE id > ? ORDER BY id DESC LIMIT ?", (after, limit))
            return [dict(r) for r in rows][::-1]
