# -- this is market analysis (FAST)
import pandas as pd
import sqlite3
import time
from datetime import date
import agent_config as ac
import srv_db_sql as sdb


def set_sqlite_fast_pragmas(conn: sqlite3.Connection):
    cur = conn.cursor()
    cur.execute("PRAGMA journal_mode=WAL;")
    cur.execute("PRAGMA synchronous=NORMAL;")
    cur.execute("PRAGMA temp_store=MEMORY;")
    cur.execute("PRAGMA cache_size=-200000;")  # ~200MB if available (negative = KB)
    cur.execute("PRAGMA foreign_keys=OFF;")
    conn.commit()


def create_symbol_table(conn, src_table: str, symbol: str, table_name: str):
    cur = conn.cursor()
    cur.execute(f"DROP TABLE IF EXISTS {table_name};")
    cur.execute(f"""
        CREATE TABLE {table_name} AS
        SELECT * FROM {src_table} WHERE sym = ?;
    """, (symbol,))
    conn.commit()

    cnt = cur.execute(f"SELECT COUNT(*) FROM {table_name};").fetchone()[0]
    print(f"Created table '{table_name}' with {cnt} rows for {symbol}")

    # index for typical queries
    idx_name = f"idx_{table_name}_sym_dt_exp_stk_typ"
    cur.execute(
        "SELECT 1 FROM sqlite_master WHERE type='index' AND name=?;",
        (idx_name,)
    )
    if cur.fetchone() is None:
        cur.execute(f"CREATE INDEX {idx_name} ON {table_name}(sym, dt, expdt, stk, typ);")
        conn.commit()
        print(f"Created index '{idx_name}'")


def ensure_columns(conn, table: str, col_defs: dict):
    """
    col_defs: {"prem":"REAL", "d_to_e":"INTEGER", "ppd":"REAL"}
    """
    cur = conn.cursor()
    cur.execute(f"PRAGMA table_info({table});")
    existing = {r[1] for r in cur.fetchall()}

    for col, ctype in col_defs.items():
        if col not in existing:
            cur.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ctype};")
            print(f"Added column: {col}")
    conn.commit()


def calc_prem_dtoe_ppd_fast(conn, table="nifty"):
    """
    Much faster than 3 full table UPDATEs:
      - Uses ONE UPDATE statement to set prem, d_to_e, ppd
      - Uses lot column if available; falls back to 75
    """
    ensure_columns(conn, table, {"prem": "REAL", "d_to_e": "INTEGER", "ppd": "REAL"})

    cur = conn.cursor()

    # detect if lot column exists
    cur.execute(f"PRAGMA table_info({table});")
    cols = {r[1] for r in cur.fetchall()}
    lot_expr = "COALESCE(lot, 75)" if "lot" in cols else "75"

    # single pass update
    cur.execute(f"""
        UPDATE {table}
        SET
            prem  = lst * {lot_expr},
            d_to_e = CAST(julianday(expdt) - julianday(dt) AS INTEGER),
            ppd   = CASE
                        WHEN (julianday(expdt) - julianday(dt)) > 0
                        THEN (lst * {lot_expr}) / (julianday(expdt) - julianday(dt))
                        ELSE NULL
                    END
        ;
    """)
    conn.commit()
    print("Updated prem, d_to_e, ppd (single pass)")


def verify_missing_days_fast(conn, table="nifty", start_from=date(2025, 8, 1)):
    """
    Fast missing-day check:
      - expected trading days from ac.getTradnigRange()
      - present distinct date(dt) from table only for required range
    """
    cur = conn.cursor()

    tdays = ac.getTradnigRange()  # list[date]
    tdays = [d for d in tdays if d >= start_from]
    if not tdays:
        print("No trading days returned by ac.getTradnigRange() for given start.")
        return []

    min_d = tdays[0].strftime("%Y-%m-%d")
    max_d = tdays[-1].strftime("%Y-%m-%d")

    rows = cur.execute(f"""
        SELECT DISTINCT date(dt) AS d
        FROM {table}
        WHERE date(dt) BETWEEN date(?) AND date(?)
        ORDER BY d;
    """, (min_d, max_d)).fetchall()

    present = {r[0] for r in rows if r and r[0]}
    missing = [d.strftime("%Y-%m-%d") for d in tdays if d.strftime("%Y-%m-%d") not in present]

    if not missing:
        print(f"OK: {table} has data for all trading days from {min_d} to {max_d}")
    else:
        print(f"Missing {table} days: {len(missing)}")
        print("Last missing dates:", missing[-30:])

    return missing


if __name__ == "__main__":
    start_time = time.time()
    tdt, pdt = ac.getTradeDates()
    print("Today:", date.today(), "Trade Date:", tdt, "Prev Trade Date:", pdt)

    conn = sdb.getConn("nse_fo.db")
    try:
        set_sqlite_fast_pragmas(conn)

        # build symbol tables
        #create_symbol_table(conn, "nsefo", "NIFTY", "nifty")
        #create_symbol_table(conn, "nsefo", "BANKNIFTY", "banknifty")
        #create_symbol_table(conn, "nsefo", "RELIANCE", "reliance")
        #create_symbol_table(conn, "nsefo", "TCS", "tcs")
        #create_symbol_table(conn, "nsefo", "DIXON", "dixon")

        create_symbol_table(conn, "nsefo", "HAL", "hal")

        # calc only on nifty (fast single update)
        calc_prem_dtoe_ppd_fast(conn, table="nifty")

        # missing check (fast range query)
        missing_days = verify_missing_days_fast(conn, table="nifty", start_from=date(2025, 8, 1))
        print("Missing NIFTY days:", missing_days)

    finally:
        try:
            conn.close()
        except Exception:
            pass
        end_time = time.time()
        print("Start time:", time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(start_time)))
        print("End time  :", time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(end_time)))
        print("Elapsed(s):", round(end_time - start_time, 3))
