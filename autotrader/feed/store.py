"""MySQL storage for the feed engine (database rcstock, same login as rcstock\\market).

DB settings are read from (first found wins per key): environment, autotrader\\.env, market\\.env.
"""
import os
import warnings
from datetime import datetime, timedelta
from pathlib import Path

import mysql.connector

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent                       # rcstock
ENV_FILES = [HERE.parent / ".env", ROOT / "market" / ".env"]

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS candle_intraday (
  symbol     VARCHAR(40)      NOT NULL COMMENT 'NSE symbol, or NIFTY / BANKNIFTY for the indices',
  tf         TINYINT UNSIGNED NOT NULL COMMENT 'bar size in minutes: 1 5 15 30 60',
  dt         DATETIME         NOT NULL COMMENT 'bar start, IST, aligned to 09:15',
  open       DECIMAL(14,4)    NOT NULL,
  high       DECIMAL(14,4)    NOT NULL,
  low        DECIMAL(14,4)    NOT NULL,
  close      DECIMAL(14,4)    NOT NULL,
  volume     BIGINT UNSIGNED  NOT NULL DEFAULT 0 COMMENT '0 for indices',
  complete   TINYINT(1)       NOT NULL DEFAULT 1 COMMENT '0 = bar still building',
  source     VARCHAR(16)      NOT NULL COMMENT 'dhan / zerodha (live ticks), dhan-hist / zerodha-hist (history API)',
  updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (symbol, tf, dt),
  KEY ix_tf_dt (tf, dt)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    """CREATE TABLE IF NOT EXISTS feed_status (
  engine     VARCHAR(20)  NOT NULL PRIMARY KEY,
  status     VARCHAR(20)  NOT NULL COMMENT 'starting running stopped error holiday',
  source     VARCHAR(16)  NULL COMMENT 'feed in use right now',
  feeds      VARCHAR(255) NULL COMMENT 'state of every feed',
  last_tick  DATETIME     NULL,
  last_bar   DATETIME     NULL COMMENT 'last finished 1-minute bar written',
  bars_today INT UNSIGNED NULL,
  message    VARCHAR(500) NULL,
  started_at DATETIME     NULL,
  updated_at DATETIME     NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
]

COLS = ("symbol", "tf", "dt", "open", "high", "low", "close", "volume", "complete", "source")


def _env():
    vals = {}
    for f in ENV_FILES:
        if f.exists():
            for line in f.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    vals.setdefault(k.strip(), v.strip())
    return lambda k, d=None: os.environ.get(k) or vals.get(k) or d


class Store:
    def __init__(self):
        env = _env()
        self.kw = dict(host=env("DB_HOST", "localhost"), port=int(env("DB_PORT", "3306")),
                       user=env("DB_USER", "raxst"), password=env("DB_PASS", ""),
                       database=env("DB_NAME", "rcstock"), charset="utf8mb4",
                       use_pure=env("DB_USE_PURE", "1") != "0", autocommit=True)
        self.cn = None

    def conn(self):
        if self.cn is not None:
            try:
                self.cn.ping(reconnect=True, attempts=3, delay=2)
                return self.cn
            except mysql.connector.Error:
                self.cn = None
        try:
            self.cn = mysql.connector.connect(**self.kw)
        except mysql.connector.Error as e:
            if getattr(e, "errno", None) in (1273, 1115) or "collation" in str(e).lower():
                self.cn = mysql.connector.connect(**self.kw, collation="utf8mb4_general_ci")
            else:
                raise
        return self.cn

    def execute(self, sql, params=None, many=False):
        cur = self.conn().cursor()
        try:
            if many:
                cur.executemany(sql, params)
            else:
                cur.execute(sql, params or ())
            return cur.rowcount
        finally:
            cur.close()

    def query(self, sql, params=None):
        cur = self.conn().cursor()
        try:
            cur.execute(sql, params or ())
            return cur.fetchall()
        finally:
            cur.close()

    def init(self):
        for s in SCHEMA:
            self.execute(s)

    # ---- bars ----
    def upsert(self, rows, chunk=500):
        """rows: (symbol, tf, dt, o, h, l, c, v, complete, source)."""
        if not rows:
            return 0
        sql = (f"INSERT INTO candle_intraday ({', '.join(COLS)}) VALUES ({', '.join(['%s'] * len(COLS))}) "
               "ON DUPLICATE KEY UPDATE " + ", ".join(f"{c}=VALUES({c})" for c in COLS[3:]))
        rows = [(s, int(tf), dt, float(o), float(h), float(l), float(c), int(v or 0), int(cp), src)
                for s, tf, dt, o, h, l, c, v, cp, src in rows]
        for i in range(0, len(rows), chunk):
            self.execute(sql, rows[i:i + chunk], many=True)
        return len(rows)

    def day_1m(self, day, symbols=None):
        """{symbol: {minute: (o, h, l, c, v)}} of the stored 1-minute bars for one day."""
        sql = ("SELECT symbol, dt, open, high, low, close, volume FROM candle_intraday "
               "WHERE tf = 1 AND dt >= %s AND dt < %s")
        params = [datetime.combine(day, datetime.min.time()), datetime.combine(day + timedelta(days=1),
                                                                                datetime.min.time())]
        if symbols:
            sql += f" AND symbol IN ({', '.join(['%s'] * len(symbols))})"
            params += list(symbols)
        out = {}
        for s, dt, o, h, l, c, v in self.query(sql, params):
            out.setdefault(s, {})[dt] = (float(o), float(h), float(l), float(c), int(v))
        return out

    # ---- status ----
    def status(self, engine, **kw):
        kw["updated_at"] = datetime.now()
        cols = ["engine"] + list(kw)
        sql = (f"INSERT INTO feed_status ({', '.join(cols)}) VALUES ({', '.join(['%s'] * len(cols))}) "
               "ON DUPLICATE KEY UPDATE " + ", ".join(f"{c}=VALUES({c})" for c in kw))
        try:
            self.execute(sql, [engine] + list(kw.values()))
        except mysql.connector.Error as e:
            warnings.warn(f"feed_status not updated: {e}")

    def status_rows(self):
        return self.query("SELECT engine, status, source, feeds, last_tick, last_bar, bars_today, message, "
                          "started_at, updated_at FROM feed_status")

    def summary(self, day):
        return self.query("""SELECT tf, COUNT(DISTINCT symbol), COUNT(*), MIN(dt), MAX(dt), SUM(complete = 0)
                             FROM candle_intraday WHERE dt >= %s AND dt < %s GROUP BY tf ORDER BY tf""",
                          (datetime.combine(day, datetime.min.time()),
                           datetime.combine(day + timedelta(days=1), datetime.min.time())))
