"""smart - database: connection helpers and the sm_* tables (in stockdata, next to tblcm_min)."""
import json
import os
import threading
from datetime import date, datetime
from decimal import Decimal

import mysql.connector

import config

_local = threading.local()


def conn():
    """One connection per thread (Flask request threads + the live poller)."""
    c = getattr(_local, "c", None)
    if c is not None:
        try:
            c.ping(reconnect=True, attempts=2, delay=1)
            return c
        except Exception:
            pass
    kw = dict(config.DB, autocommit=True)
    if os.environ.get("DB_USE_PURE") == "1":
        kw["use_pure"] = True
    c = mysql.connector.connect(**kw)
    _local.c = c
    return c


def _clean(v):
    if isinstance(v, Decimal):
        return float(v)
    return v


def q(sql, args=()):
    cur = conn().cursor(dictionary=True)
    cur.execute(sql, args)
    rows = [{k: _clean(v) for k, v in r.items()} for r in cur.fetchall()]
    cur.close()
    return rows


def q1(sql, args=()):
    rows = q(sql, args)
    return rows[0] if rows else None


def ex(sql, args=()):
    cur = conn().cursor()
    cur.execute(sql, args)
    last = cur.lastrowid
    cur.close()
    return last


def jdump(o):
    def d(x):
        if isinstance(x, (datetime, date)):
            return x.isoformat(sep=" ") if isinstance(x, datetime) else x.isoformat()
        if isinstance(x, Decimal):
            return float(x)
        raise TypeError(type(x))
    return json.dumps(o, default=d)


SCHEMA = [
    """CREATE TABLE IF NOT EXISTS sm_stock (
  nsecode     VARCHAR(20) NOT NULL PRIMARY KEY,
  for_trade   TINYINT     NOT NULL DEFAULT 0 COMMENT '1 = considered by live and simulation',
  my_analysis TEXT        NULL     COMMENT 'own notes - sent to the AI',
  updated_at  TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    """CREATE TABLE IF NOT EXISTS sm_level (
  id         INT AUTO_INCREMENT PRIMARY KEY,
  nsecode    VARCHAR(20)   NOT NULL,
  kind       CHAR(1)       NOT NULL COMMENT 'S = support, R = resistance',
  price      DECIMAL(12,2) NOT NULL,
  note       VARCHAR(200)  NULL,
  created_at TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY ix_sym (nsecode)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    """CREATE TABLE IF NOT EXISTS sm_strategy (
  id         INT AUTO_INCREMENT PRIMARY KEY,
  body       MEDIUMTEXT NOT NULL COMMENT 'master 1-hour strategy instruction - newest row is used',
  created_at TIMESTAMP  NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    """CREATE TABLE IF NOT EXISTS sm_session (
  id         INT AUTO_INCREMENT PRIMARY KEY,
  mode       VARCHAR(4)  NOT NULL COMMENT 'live or sim',
  name       VARCHAR(100) NOT NULL,
  start_date DATE        NULL,
  cur_ts     DATETIME    NULL COMMENT 'last hourly candle processed',
  model      VARCHAR(40) NULL COMMENT 'sim: AI model chosen, live: NULL = settings',
  stocks     TEXT        NULL COMMENT 'sim: stocks chosen (comma list), NULL = stocks set for trade',
  status     VARCHAR(10) NOT NULL DEFAULT 'active' COMMENT 'active or closed',
  created_at TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    """CREATE TABLE IF NOT EXISTS sm_trade (
  id          INT AUTO_INCREMENT PRIMARY KEY,
  session_id  INT           NOT NULL,
  nsecode     VARCHAR(20)   NOT NULL,
  side        VARCHAR(4)    NOT NULL DEFAULT 'BUY',
  status      VARCHAR(10)   NOT NULL COMMENT 'OPEN CLOSED CANCELLED',
  qty         INT           NOT NULL,
  entry_ts    DATETIME      NOT NULL,
  entry_px    DECIMAL(12,2) NOT NULL,
  sl          DECIMAL(12,2) NULL,
  target      DECIMAL(12,2) NULL,
  exit_ts     DATETIME      NULL,
  exit_px     DECIMAL(12,2) NULL,
  exit_reason VARCHAR(200)  NULL,
  pnl         DECIMAL(14,2) NULL,
  ai_reason   TEXT          NULL,
  created_at  TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY ix_sess (session_id, nsecode, status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    """CREATE TABLE IF NOT EXISTS sm_analysis (
  session_id INT         NOT NULL,
  nsecode    VARCHAR(20) NOT NULL,
  trade_date DATE        NOT NULL,
  ts         DATETIME    NOT NULL COMMENT 'last candle the analysis was made on',
  data       TEXT        NOT NULL COMMENT 'JSON from analysis.py',
  PRIMARY KEY (session_id, nsecode, trade_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    """CREATE TABLE IF NOT EXISTS sm_decision (
  id            INT AUTO_INCREMENT PRIMARY KEY,
  session_id    INT          NOT NULL,
  nsecode       VARCHAR(20)  NOT NULL,
  ts            DATETIME     NOT NULL COMMENT 'candle the decision was made on (at its close)',
  model         VARCHAR(40)  NOT NULL,
  action        VARCHAR(10)  NOT NULL COMMENT 'BUY WAIT HOLD EXIT UPDATE SL TARGET ERROR',
  detail        TEXT         NULL     COMMENT 'JSON returned by the AI',
  reason        TEXT         NULL,
  in_tokens     INT          NULL,
  out_tokens    INT          NULL,
  cost_usd      DECIMAL(10,5) NULL,
  created_at    TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY ix_sess (session_id, ts)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    """CREATE TABLE IF NOT EXISTS sm_pending (
  session_id INT         NOT NULL,
  ts         DATETIME    NOT NULL COMMENT 'candle waiting for a pasted (manual) AI answer',
  nsecode    VARCHAR(20) NOT NULL,
  section    MEDIUMTEXT  NOT NULL COMMENT 'this stock part of the prompt',
  why        VARCHAR(100) NULL,
  prop       TEXT        NULL COMMENT 'proposed decision JSON (not applied until accepted)',
  prop_model VARCHAR(60) NULL,
  prop_in    INT         NULL,
  prop_out   INT         NULL,
  prop_cost  DECIMAL(10,5) NULL COMMENT 'cost of all model calls for this stock and candle',
  prop_err   VARCHAR(500) NULL,
  created_at TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (session_id, ts, nsecode)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
]

DEFAULT_STRATEGY = """# 1-hour trading strategy (edit me)
Cash segment, long (buy) trades only, hourly candles.

Entry
- Prefer a fresh bullish cross of the close above the 50 SMA, with the 50 SMA slope flat or rising.
- RSI(14) should be rising and between 50 and 70 at entry.
- Do not buy just under a resistance level; buying near a support level is better.
- Stop loss below the nearest support or the last swing low. Target at the next resistance.
  Reward should be at least 2 x risk.

Manage an open trade
- Hold while price stays above the 50 SMA.
- Exit if an hourly close is below the 50 SMA, or RSI falls below 40.
- Raise the stop loss to entry once price has moved 1 x risk in favour.
"""


def init():
    for ddl in SCHEMA:
        ex(ddl)
    if not q1("SELECT 1 AS x FROM information_schema.columns WHERE table_schema=DATABASE() "
              "AND table_name='sm_session' AND column_name='stocks'"):
        ex("ALTER TABLE sm_session ADD COLUMN stocks TEXT NULL COMMENT 'sim: stocks chosen (comma list)' AFTER model")
    for col, ddl in (("prop", "TEXT NULL"), ("prop_model", "VARCHAR(60) NULL"), ("prop_in", "INT NULL"),
                     ("prop_out", "INT NULL"), ("prop_cost", "DECIMAL(10,5) NULL"), ("prop_err", "VARCHAR(500) NULL")):
        if not q1("SELECT 1 AS x FROM information_schema.columns WHERE table_schema=DATABASE() "
                  "AND table_name='sm_pending' AND column_name=%s", (col,)):
            ex(f"ALTER TABLE sm_pending ADD COLUMN {col} {ddl}")
    if not q1("SELECT id FROM sm_strategy LIMIT 1"):
        ex("INSERT INTO sm_strategy (body) VALUES (%s)", (DEFAULT_STRATEGY,))
    if not q1("SELECT id FROM sm_session WHERE mode='live'"):
        ex("INSERT INTO sm_session (mode, name, status) VALUES ('live', 'Live', 'active')")


# ---------------------------------------------------------------- candles
def symbols():
    return [r["nsecode"] for r in q(
        "SELECT DISTINCT nsecode FROM tblcm_min WHERE src=%s AND tf=%s ORDER BY nsecode", (config.SRC, config.TF))]


def candles(sym, upto=None, limit=config.LOAD_BARS):
    """Last `limit` hourly candles for sym with ts <= upto (no look-ahead), oldest first."""
    sql = "SELECT ts, opn, hgh, low, cls, vol FROM tblcm_min WHERE src=%s AND tf=%s AND nsecode=%s"
    args = [config.SRC, config.TF, sym]
    if upto is not None:
        sql += " AND ts <= %s"
        args.append(upto)
    sql += " ORDER BY ts DESC LIMIT %s"
    args.append(int(limit))
    return list(reversed(q(sql, tuple(args))))


def levels(sym):
    return q("SELECT id, kind, price, note FROM sm_level WHERE nsecode=%s ORDER BY price DESC", (sym,))


def strategy():
    r = q1("SELECT id, body, created_at FROM sm_strategy ORDER BY id DESC LIMIT 1")
    return r or {"id": 0, "body": DEFAULT_STRATEGY, "created_at": None}


def stock(sym):
    return q1("SELECT * FROM sm_stock WHERE nsecode=%s", (sym,)) or {"nsecode": sym, "for_trade": 0, "my_analysis": ""}


def for_trade():
    return [r["nsecode"] for r in q("SELECT nsecode FROM sm_stock WHERE for_trade=1 ORDER BY nsecode")]
