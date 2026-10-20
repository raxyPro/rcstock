"""Load a CSV export (made by export_csv.py) into a MySQL database - the offline / test copy.

1. Fill in MYSQL below (or leave password empty to be asked for it).
2. python tools\\import_csv.py                       newest folder in market\\exports
   python tools\\import_csv.py D:\\xfer\\rcstock_20261020_1830
   python tools\\import_csv.py <folder> --replace     empty the exported tables first (first load / full refresh)
3. Rebuild what is derived from the prices, with a market folder whose .env points at the same database:
       market bars        (rebuilds everything after --replace, otherwise only what changed)
       market scans

Modes
  merge    (default) add new rows and update existing ones. Use it for daily --since exports.
  replace  empty each exported table, then load it. Tables exported with --since (price_daily) are never
           emptied - their rows are merged - so a top-up can't wipe the history.

Missing tables are created from db\\schema.sql (needs the market folder next to this script).
"""
import argparse
import csv
import getpass
import json
import sys
import time
from pathlib import Path

# ----------------------------------------------------------------- target database
MYSQL = {
    "host": "localhost",
    "port": 3306,
    "user": "raxst",
    "password": "",                 # empty = ask when the script runs
    "database": "rcstock_offline",
}
CSV_DIR = ""                        # export folder; empty = command line, else the newest in market\exports
MODE = "merge"                      # merge | replace   (--replace / --merge on the command line win)
CREATE_TABLES = True                # create missing tables / views from db\schema.sql
USE_PURE = True                     # pure-Python MySQL driver; False = faster C extension (if it doesn't crash)

BATCH = 5000
NULL = r"\N"
BASE = Path(__file__).resolve().parent.parent
csv.field_size_limit(10_000_000)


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


def find_folder(arg):
    if arg or CSV_DIR:
        f = Path(arg or CSV_DIR)
    else:
        runs = sorted((BASE / "exports").glob("*/manifest.json"), key=lambda p: p.stat().st_mtime)
        if not runs:
            sys.exit(f"no export found in {BASE / 'exports'} - give the folder:  python tools\\import_csv.py <folder>")
        f = runs[-1].parent
    if not (f / "manifest.json").exists():
        sys.exit(f"{f} has no manifest.json - is it a folder made by export_csv.py?")
    return f


def create_schema(cur, missing):
    schema = BASE / "db" / "schema.sql"
    if not schema.exists():
        sys.exit(f"tables missing ({', '.join(missing)}) and {schema} not found - run  market init-db  on this database first")
    import re
    text = re.sub(r"--[^\n]*", "", schema.read_text(encoding="utf-8"))
    for stmt in [s.strip() for s in text.split(";") if s.strip()]:
        try:
            cur.execute(stmt)
        except Exception as e:                    # e.g. a view owned by another MySQL user
            print(f"  schema: skipped one statement ({str(e).splitlines()[0][:120]})")
    print(f"  created missing tables from {schema.name}: {', '.join(missing)}")


def table_info(cur, t):
    cur.execute("""SELECT COLUMN_NAME, COLUMN_KEY FROM information_schema.COLUMNS
                   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s ORDER BY ORDINAL_POSITION""", (t,))
    rows = cur.fetchall()
    return [r[0] for r in rows], {r[0] for r in rows if r[1] == "PRI"}


def security_clash(cur, path):
    """Rows whose (exchange, symbol, sec_type) exists in the target under another security_id."""
    with open(path, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    cur.execute("SELECT security_id, exchange, symbol, sec_type FROM security")
    have = {(e, s, t): i for i, e, s, t in cur.fetchall()}
    return [f"{r['exchange']}:{r['symbol']} (export id {r['security_id']}, here {have[k]})"
            for r in rows for k in [(r["exchange"], r["symbol"], r["sec_type"])]
            if k in have and str(have[k]) != r["security_id"]]


def load(cur, cn, folder, t, cols_here, keys, partial):
    path = folder / f"{t}.csv"
    with open(path, newline="", encoding="utf-8") as fh:
        rd = csv.reader(fh)
        head = next(rd)
        use = [i for i, c in enumerate(head) if c in cols_here]
        dropped = [c for c in head if c not in cols_here]
        if dropped:
            print(f"  {t}: columns not in this database, ignored: {', '.join(dropped)}")
        names = [head[i] for i in use]
        upd = [c for c in names if c not in keys]
        sql = (f"INSERT INTO `{t}` ({', '.join(f'`{c}`' for c in names)}) VALUES ({', '.join(['%s'] * len(names))})"
               + (" ON DUPLICATE KEY UPDATE " + ", ".join(f"`{c}`=VALUES(`{c}`)" for c in upd) if upd else ""))
        if not upd:
            sql = sql.replace("INSERT INTO", "INSERT IGNORE INTO", 1)
        n, batch = 0, []
        for row in rd:
            batch.append([None if row[i] == NULL else row[i] for i in use])
            if len(batch) >= BATCH:
                cur.executemany(sql, batch)
                n += len(batch)
                batch = []
                if n % 200000 == 0:
                    cn.commit()
                    print(f"    {t}: {n:,} rows")
        if batch:
            cur.executemany(sql, batch)
            n += len(batch)
    cn.commit()
    return n


def main(argv=None):
    ap = argparse.ArgumentParser(description="Load a market CSV export into MySQL")
    ap.add_argument("folder", nargs="?", help="export folder (has manifest.json)")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--replace", action="store_true", help="empty the exported tables first")
    g.add_argument("--merge", action="store_true", help="add / update rows (default)")
    ap.add_argument("--yes", action="store_true", help="don't ask before --replace")
    a = ap.parse_args(argv)
    mode = "replace" if a.replace else "merge" if a.merge else MODE
    folder = find_folder(a.folder)
    man = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))

    try:
        import mysql.connector
    except ImportError:
        sys.exit("mysql-connector-python is missing:  python -m pip install mysql-connector-python")
    login = dict(MYSQL)
    if not login["password"]:
        login["password"] = getpass.getpass(f"MySQL password for {login['user']}@{login['host']}: ")
    src = man["source"]
    if (src["host"], int(src["port"]), src["database"]) == (login["host"], int(login["port"]), login["database"]):
        sys.exit(f"target {login['database']}@{login['host']} is the database this export came from - nothing to do")

    db = login.pop("database")
    try:
        cn = mysql_connect(mysql.connector, **login, autocommit=False)
    except mysql.connector.Error as e:
        sys.exit(f"can't connect to {login['host']}:{login['port']} as {login['user']}: {e}")
    cur = cn.cursor(buffered=True)
    try:
        cur.execute(f"CREATE DATABASE IF NOT EXISTS `{db}` CHARACTER SET utf8mb4")
    except Exception:
        pass                                   # no CREATE right: it must exist already
    try:
        cur.execute(f"USE `{db}`")
    except Exception as e:
        sys.exit(f"can't use database {db}: {e}\nCreate it as MySQL root:  CREATE DATABASE {db}; "
                 f"GRANT ALL ON {db}.* TO '{login['user']}'@'localhost';")

    tables = man["tables"]
    cur.execute("SELECT TABLE_NAME FROM information_schema.TABLES WHERE TABLE_SCHEMA = DATABASE()")
    present = {r[0] for r in cur.fetchall()}
    missing = [t for t in tables if t not in present]
    if missing:
        if not CREATE_TABLES:
            sys.exit(f"tables missing in {db}: {', '.join(missing)} - run  market init-db  first")
        create_schema(cur, missing)
        cn.commit()

    print(f"import {folder.name} ({man['kind']}, exported {man['exported_at']}) into {db}@{login['host']}, mode {mode}")
    if mode == "merge" and "security" in tables and "security" in present:
        clash = security_clash(cur, folder / "security.csv")
        if clash:
            sys.exit(f"{len(clash)} stocks have a different security_id in {db} than in the export, e.g. "
                     f"{'; '.join(clash[:3])}.\nThis database wasn't filled from these exports - load it once with --replace.")
    if mode == "replace" and not a.yes:
        full = [t for t, i in tables.items() if not i["partial"]]
        if input(f"Empty {len(full)} tables in {db} ({', '.join(full)}) and reload them? [y/N] ").strip().lower() != "y":
            sys.exit("cancelled")

    t0 = time.time()
    cur.execute("SET FOREIGN_KEY_CHECKS = 0")
    for t, info in tables.items():
        cols_here, keys = table_info(cur, t)
        if mode == "replace" and not info["partial"]:
            try:
                cur.execute(f"TRUNCATE TABLE `{t}`")
            except Exception:
                cur.execute(f"DELETE FROM `{t}`")
            cn.commit()
        n = load(cur, cn, folder, t, set(cols_here), keys, info["partial"])
        print(f"  {t:<17} {n:>10,} rows {'merged' if mode == 'merge' or info['partial'] else 'loaded'}")
    if mode == "replace":
        try:
            cur.execute("DELETE FROM build_state")    # next  market bars  rebuilds every stock in full
        except Exception:
            pass
    cur.execute("SET FOREIGN_KEY_CHECKS = 1")
    cn.commit()
    cur.execute("SELECT COUNT(*), MIN(trade_date), MAX(trade_date) FROM price_daily")
    n, lo, hi = cur.fetchone()
    cn.close()
    print(f"done in {time.time() - t0:.0f}s - {db} now has {n:,} daily prices, {lo} to {hi}")
    print("next, from a market folder whose .env has DB_NAME=" + db + ":  market bars   then   market scans")
    return 0


if __name__ == "__main__":
    sys.exit(main())
