"""Export the downloaded data (Zerodha prices + the stock / index lists they hang on) to CSV files.

Only tables that are filled from outside are exported. Everything derived from them - weekly / monthly bars,
indicators, candle patterns, scans - is rebuilt on the other side with  market bars --full  and  market scans.

    python tools\\export_csv.py                      full export (all prices)
    python tools\\export_csv.py --since last        daily top-up: prices fetched since the previous export started
    python tools\\export_csv.py --since 2026-10-01   prices fetched on/after that day, other tables in full
    python tools\\export_csv.py --out D:\\xfer        write somewhere else (default market\\exports)

Output: a folder  rcstock_YYYYMMDD_HHMM  with one CSV per table and manifest.json.
CSV: UTF-8, header row, comma separated, NULL written as \\N, dates as YYYY-MM-DD.

The MySQL login comes from the settings below; leave them empty to use market\\.env.
"""
import argparse
import csv
import json
import os
import sys
import time
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

# ----------------------------------------------------------------- source database (empty = market\.env)
MYSQL = {
    "host": "",
    "port": "",
    "user": "",
    "password": "",
    "database": "",
}

# ----------------------------------------------------------------- what is exported
# Zerodha data: prices, instrument tokens, load status, detected splits / bonuses
ZERODHA_TABLES = ["provider", "security_map", "price_daily", "sync_state", "corp_action"]
# what the prices hang on: stock master, NSE index lists, NSE / BSE stock lists, your watchlists
REFERENCE_TABLES = ["security", "index_master", "index_membership", "listing", "watchlist", "watchlist_item",
                    "fno_stock"]
TABLES = REFERENCE_TABLES + ZERODHA_TABLES

NULL = r"\N"
BASE = Path(__file__).resolve().parent.parent
USE_PURE = True        # set from DB_USE_PURE in market\.env below (default pure-Python driver)


def env_login():
    env = {}
    f = BASE / ".env"
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip()
    global USE_PURE
    USE_PURE = env.get("DB_USE_PURE", "1") != "0"
    return {
        "host": MYSQL["host"] or env.get("DB_HOST", "localhost"),
        "port": int(MYSQL["port"] or env.get("DB_PORT", "3306")),
        "user": MYSQL["user"] or env.get("DB_USER", "raxst"),
        "password": MYSQL["password"] or env.get("DB_PASS", ""),
        "database": MYSQL["database"] or env.get("DB_NAME", "rcstock"),
    }


def mysql_connect(mysql_connector, **kw):
    """Connect with the pure-Python driver (the C extension crashes Python with some servers, e.g. XAMPP MariaDB
    on Windows Server). MariaDB doesn't know MySQL 8's default utf8mb4_0900_ai_ci, so retry with a collation
    both understand."""
    kw.setdefault("use_pure", USE_PURE)
    try:
        return mysql_connector.connect(charset="utf8mb4", **kw)
    except mysql_connector.Error as e:
        if getattr(e, "errno", None) in (1273, 1115) or "collation" in str(e).lower():
            return mysql_connector.connect(charset="utf8mb4", collation="utf8mb4_general_ci", **kw)
        raise


def cell(v):
    if v is None:
        return NULL
    if isinstance(v, datetime):
        return v.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, Decimal):
        return format(v, "f")
    if isinstance(v, (bytes, bytearray)):
        return v.decode("utf-8")
    return v


def main(argv=None):
    ap = argparse.ArgumentParser(description="Export downloaded market data to CSV")
    ap.add_argument("--since", help="price_daily: only rows fetched on/after this day (YYYY-MM-DD), or 'last' = "
                                    "since the previous export started")
    ap.add_argument("--out", help="parent folder for the export (default market\\exports)")
    a = ap.parse_args(argv)
    started = datetime.now().replace(microsecond=0)
    out = Path(a.out) if a.out else BASE / "exports"
    marker = out / "last_export.txt"
    if a.since == "last":
        if marker.exists():
            a.since = marker.read_text(encoding="utf-8").strip()
            print(f"prices fetched since the last export ({a.since})")
        else:
            a.since = None
            print(f"no earlier export in {out} - doing a full export")
    if a.since:
        try:
            datetime.fromisoformat(a.since)    # validate: YYYY-MM-DD or YYYY-MM-DD HH:MM:SS
        except ValueError:
            sys.exit(f"--since {a.since}: use YYYY-MM-DD or 'last'")

    try:
        import mysql.connector
    except ImportError:
        sys.exit("mysql-connector-python is missing:  python -m pip install mysql-connector-python")
    login = env_login()
    try:
        cn = mysql_connect(mysql.connector, **login)
    except mysql.connector.Error as e:
        sys.exit(f"can't connect to {login['database']} on {login['host']}:{login['port']} as {login['user']}: {e}")
    folder = out / f"{login['database']}_{started:%Y%m%d_%H%M%S}"
    folder.mkdir(parents=True, exist_ok=True)

    cur = cn.cursor()
    cur.execute("SELECT TABLE_NAME FROM information_schema.TABLES WHERE TABLE_SCHEMA = DATABASE()")
    present = {r[0] for r in cur.fetchall()}
    cur.close()

    manifest = {"exported_at": datetime.now().isoformat(timespec="seconds"),
                "source": {"host": login["host"], "port": login["port"], "database": login["database"]},
                "kind": f"prices fetched since {a.since}" if a.since else "full",
                "since": a.since, "null": NULL, "tables": {}}
    t0 = time.time()
    for t in TABLES:
        if t not in present:
            print(f"  {t:<17} not in this database - skipped")
            continue
        where, params = "", ()
        if t == "price_daily" and a.since:
            where, params = " WHERE fetched_at >= %s", (a.since,)
        cur = cn.cursor(buffered=False)       # stream large tables instead of loading them into memory
        cur.execute(f"SELECT * FROM `{t}`{where}", params)
        cols = [d[0] for d in cur.description]
        n = 0
        with open(folder / f"{t}.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(cols)
            while True:
                rows = cur.fetchmany(20000)
                if not rows:
                    break
                w.writerows([cell(v) for v in r] for r in rows)
                n += len(rows)
        cur.close()
        manifest["tables"][t] = {"rows": n, "columns": cols, "partial": bool(where)}
        print(f"  {t:<17} {n:>10,} rows")
    cn.close()
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    # next  --since last  starts here; 10 minutes early so clock differences can't skip rows (overlap is harmless)
    from datetime import timedelta
    marker.write_text((started - timedelta(minutes=10)).isoformat(sep=" "), encoding="utf-8")
    size = sum(f.stat().st_size for f in folder.iterdir()) / 1e6
    print(f"exported to {folder}  ({size:.1f} MB, {time.time() - t0:.0f}s)")
    print("load it elsewhere with:  python tools\\import_csv.py " + str(folder))
    return 0


if __name__ == "__main__":
    sys.exit(main())
