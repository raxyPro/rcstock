"""MySQL helpers: connection, bulk upsert, DataFrame queries."""
import re
import warnings
from contextlib import contextmanager
from pathlib import Path

import mysql.connector
import pandas as pd

import settings

SCHEMA_FILE = Path(__file__).with_name("schema.sql")


def connect():
    try:
        return mysql.connector.connect(**settings.DB, autocommit=False, charset="utf8mb4")
    except mysql.connector.Error as e:
        # MariaDB (e.g. XAMPP 10.4) doesn't know MySQL 8's default collation utf8mb4_0900_ai_ci
        if getattr(e, "errno", None) in (1273, 1115) or "collation" in str(e).lower():
            return mysql.connector.connect(**settings.DB, autocommit=False, charset="utf8mb4",
                                           collation="utf8mb4_general_ci")
        raise


@contextmanager
def cursor(commit=True):
    cn = connect()
    cur = cn.cursor(buffered=True)      # read results fully (C-extension driver otherwise raises "Unread result found")
    try:
        yield cur
        if commit:
            cn.commit()
    except Exception:
        cn.rollback()
        raise
    finally:
        cur.close()
        cn.close()


def query_df(sql, params=None):
    cn = connect()
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)   # pandas prefers SQLAlchemy; plain DBAPI is fine here
            return pd.read_sql(sql, cn, params=params)
    finally:
        cn.close()


def scalar(sql, params=None):
    with cursor(commit=False) as cur:
        cur.execute(sql, params or ())
        row = cur.fetchone()
        return row[0] if row else None


def upsert(cur, table, cols, rows, update_cols=None, chunk=1000):
    """INSERT ... ON DUPLICATE KEY UPDATE (works on MySQL 8 and MariaDB)."""
    if not rows:
        return 0
    update_cols = update_cols if update_cols is not None else cols
    verb = "INSERT" if update_cols else "INSERT IGNORE"
    sql = f"{verb} INTO {table} ({', '.join(cols)}) VALUES ({', '.join(['%s'] * len(cols))})"
    if update_cols:
        sql += " ON DUPLICATE KEY UPDATE " + ", ".join(f"{c}=VALUES({c})" for c in update_cols)
    for i in range(0, len(rows), chunk):
        cur.executemany(sql, rows[i:i + chunk])
    return len(rows)


def init_schema():
    """Create all tables / views (safe to re-run)."""
    text = SCHEMA_FILE.read_text(encoding="utf-8")
    text = re.sub(r"--[^\n]*", "", text)
    stmts = [s.strip() for s in text.split(";") if s.strip()]
    with cursor() as cur:
        _migrate(cur)
        for s in stmts:
            cur.execute(s)
    return len(stmts)


def _migrate(cur):
    """Upgrade older layouts. Only derived tables are dropped - `market bars` rebuilds them."""
    cur.execute("""SELECT TABLE_NAME, DEFINER FROM information_schema.VIEWS
                   WHERE TABLE_SCHEMA = DATABASE() AND DEFINER <> CURRENT_USER()""")
    foreign = cur.fetchall()
    if foreign:
        cur.execute("SELECT DATABASE(), CURRENT_USER()")
        dbname, me = cur.fetchone()
        names = ", ".join(f"{dbname}.{t}" for t, _ in foreign)
        raise RuntimeError(
            f"Views owned by another MySQL user ({', '.join(sorted({d for _, d in foreign}))}) can't be replaced by {me}.\n"
            f"Run this once as MySQL root, then 'market init-db' again (views hold no data):\n\n"
            f"    DROP VIEW IF EXISTS {names};\n")
    cur.execute("DROP VIEW IF EXISTS v_weekly_sma50")
    cur.execute("DROP VIEW IF EXISTS v_monthly_sma50")
    for table in ("indicator_weekly", "indicator_monthly"):
        cur.execute("""SELECT COUNT(*) FROM information_schema.columns
                       WHERE table_schema = DATABASE() AND table_name = %s""", (table,))
        has_table = cur.fetchone()[0] > 0
        cur.execute("""SELECT COUNT(*) FROM information_schema.columns
                       WHERE table_schema = DATABASE() AND table_name = %s AND column_name = 'sma20'""", (table,))
        if has_table and cur.fetchone()[0] == 0:
            cur.execute(f"DROP TABLE {table}")          # old sma50-only layout


def provider_id(code, name=None, adjusts=True):
    with cursor() as cur:
        cur.execute("SELECT provider_id FROM provider WHERE code=%s", (code,))
        row = cur.fetchone()
        if row:
            return row[0]
        cur.execute("INSERT INTO provider (code, name, adjusts_corp_actions) VALUES (%s,%s,%s)",
                    (code, name or code, int(adjusts)))
        return cur.lastrowid
