"""Database troubleshooting for the market tool. Reads market\\.env, checks each step and says what fails.

    python tools\\dbcheck.py            all checks; creates missing tables exactly like  market init-db  (safe)
    python tools\\dbcheck.py --no-schema   connection checks only, changes nothing

Writes the same report to market\\dbcheck_report.txt - send that file if something fails.
Passwords are never printed.
"""
import argparse
import platform
import re
import socket
import sys
import traceback
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
OUT = []

HINTS = {
    1045: "user or password wrong: check DB_USER / DB_PASS in .env (XAMPP's root has an empty password by default)",
    1044: "the user may not use this database: as root run  GRANT ALL ON <db>.* TO '<user>'@'localhost';",
    1049: "the database doesn't exist: run db\\setup_user.sql as root (phpMyAdmin > SQL tab)",
    1115: "unknown character set - the MySQL library and server disagree on utf8mb4",
    1273: "MariaDB doesn't know MySQL 8's collation utf8mb4_0900_ai_ci - fixed by the utf8mb4_general_ci retry",
    1142: "the user lacks a right (CREATE / DROP / ...) on this database: GRANT ALL ON <db>.* to it",
    1227: "needs SUPER / SYSTEM_USER: usually a view created by another user - drop it as root, then retry",
    1064: "SQL syntax this server doesn't accept (old MariaDB / MySQL version?) - send the report",
    2003: "nothing answers on that host/port: is MySQL/MariaDB running (XAMPP control panel) and is DB_PORT right?",
    2005: "host name not found: check DB_HOST",
    2013: "connection dropped while logging in: often a firewall or SSL problem",
    2059: "authentication plugin problem: upgrade mysql-connector-python (python -m pip install -U mysql-connector-python)",
    2026: "SSL error: try adding  ssl_disabled=True  (tell me and I'll add it)",
}


def say(tag, msg=""):
    line = f"[{tag:^5}] {msg}" if tag else msg
    print(line)
    OUT.append(line)


def errinfo(e):
    no = getattr(e, "errno", None)
    hint = HINTS.get(no, "")
    return f"{type(e).__name__} {no or ''}: {str(e).strip()}" + (f"\n        -> {hint}" if hint else "")


PROBE = r"""
import os, sys
if os.name == "nt":                      # no "Python has stopped working" dialog for this test
    import ctypes
    ctypes.windll.kernel32.SetErrorMode(0x0001 | 0x0002 | 0x8000)
import mysql.connector
kw = dict(host=os.environ["DBC_HOST"], port=int(os.environ["DBC_PORT"]), user=os.environ["DBC_USER"],
          password=os.environ["DBC_PASS"], charset="utf8mb4", use_pure=False, connection_timeout=10)
for extra in ({}, {"collation": "utf8mb4_general_ci"}):
    try:
        c = mysql.connector.connect(**kw, **extra)
        cur = c.cursor(buffered=True); cur.execute("SELECT 1"); cur.fetchall(); c.close()
        print("works" + (" (with utf8mb4_general_ci)" if extra else "")); sys.exit(0)
    except mysql.connector.Error as e:
        err = f"error {getattr(e, 'errno', '')}: {e}"
print(err); sys.exit(1)
"""


def cext_probe(login):
    """Try the C extension in a child process; report works / error / crashed."""
    import os
    import subprocess
    env = dict(os.environ, DBC_HOST=login["host"], DBC_PORT=str(login["port"]), DBC_USER=login["user"],
               DBC_PASS=login["password"])
    try:
        r = subprocess.run([sys.executable, "-c", PROBE], env=env, capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        return "hung (no answer in 60 s)"
    out = (r.stdout or "").strip().splitlines()
    if r.returncode in (0, 1) and out:
        return out[-1]
    code = r.returncode & 0xFFFFFFFF
    return f"CRASHED Python (exit code {code:#x}{' = access violation' if code == 0xC0000005 else ''})"


def read_env():
    env, f = {}, BASE / ".env"
    if not f.exists():
        return None
    for line in f.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip()
    return env


def main(argv=None):
    ap = argparse.ArgumentParser(description="Check the market database connection")
    ap.add_argument("--no-schema", action="store_true", help="don't create tables (connection checks only)")
    a = ap.parse_args(argv)

    say("", f"market dbcheck  {datetime.now():%Y-%m-%d %H:%M:%S}")
    say("", f"Python {sys.version.split()[0]} ({platform.architecture()[0]}) on {platform.platform()}")
    say("", f"market folder {BASE}")

    # 1. library
    try:
        import mysql.connector
        cext = "yes"
        try:
            import _mysql_connector  # noqa: F401
        except ImportError:
            cext = "no (pure Python)"
        say("OK", f"mysql-connector-python {mysql.connector.__version__}, C extension: {cext}")
    except ImportError:
        say("FAIL", "mysql-connector-python not installed ->  python -m pip install mysql-connector-python")
        return finish(1)

    # 2. .env
    env = read_env()
    if env is None:
        say("FAIL", f"no .env in {BASE} - copy .env.example to .env and fill it in")
        return finish(1)
    login = {"host": env.get("DB_HOST", "localhost"), "port": int(env.get("DB_PORT", "3306") or 3306),
             "user": env.get("DB_USER", "raxst"), "password": env.get("DB_PASS", "")}
    dbname = env.get("DB_NAME", "rcstock")
    pw = login["password"]
    say("OK", f".env: host={login['host']} port={login['port']} user={login['user']} db={dbname} "
              f"password={'(empty)' if not pw else f'{len(pw)} characters'}")
    if pw != pw.strip() or pw[:1] in "\"'":
        say("WARN", "DB_PASS starts/ends with quotes or spaces - .env values are used exactly as written, no quotes")

    # 3. network
    try:
        with socket.create_connection((login["host"], login["port"]), timeout=5):
            pass
        say("OK", f"port {login['port']} on {login['host']} is open")
    except OSError as e:
        say("FAIL", f"can't reach {login['host']}:{login['port']} ({e})\n        -> {HINTS[2003]}")
        return finish(1)

    # 4. login. The pure-Python driver is tried here; the C extension in a separate process, because on some
    #    PCs (XAMPP MariaDB on Windows Server) it crashes Python outright instead of raising an error.
    attempts = [("pure Python driver", {"use_pure": True}),
                ("pure Python + collation utf8mb4_general_ci", {"use_pure": True, "collation": "utf8mb4_general_ci"})]
    cn, used = None, None
    for name, extra in attempts:
        try:
            cn = mysql.connector.connect(**login, charset="utf8mb4", connection_timeout=10, **extra)
            used = name
            say("OK", f"login works ({name})")
            break
        except Exception as e:
            say("FAIL", f"login ({name}): {errinfo(e)}")
    if cext == "yes":
        res = cext_probe(login)
        say("OK" if res == "works" else "WARN", f"C extension login: {res}")
        pure_env = (env.get("DB_USE_PURE", "1") != "0")
        if res != "works" and not pure_env:
            say("FAIL", "DB_USE_PURE=0 in .env but the C extension doesn't work here - remove that line")
        elif res != "works":
            say("", "        -> fine: market uses the pure-Python driver (DB_USE_PURE=1, the default)")
    if cn is None:
        return finish(1)
    if used != attempts[0][0]:
        say("NOTE", "only works with the collation retry - db\\conn.py does that automatically")

    cur = cn.cursor(buffered=True)
    q = lambda sql: (cur.execute(sql), cur.fetchall())[1]  # noqa: E731
    ver = q("SELECT VERSION()")[0][0]
    say("OK", f"server {ver}  ({'MariaDB' if 'mariadb' in ver.lower() else 'MySQL'})")
    say("", f"        logged in as {q('SELECT CURRENT_USER()')[0][0]}, connection collation {q('SELECT @@collation_connection')[0][0]}, "
            f"server charset {q('SELECT @@character_set_server')[0][0]}")
    say("", f"        sql_mode: {q('SELECT @@sql_mode')[0][0] or '(empty)'}")
    try:
        for (g,) in q("SHOW GRANTS"):
            say("", "        grant: " + re.sub(r"(PASSWORD|BY|AS) '[^']*'", r"\1 '***'", g))
    except Exception as e:
        say("WARN", f"can't list grants: {errinfo(e)}")

    # 5. database
    try:
        cur.execute(f"USE `{dbname}`")
        say("OK", f"database {dbname} exists and can be used")
    except Exception as e:
        say("FAIL", f"USE {dbname}: {errinfo(e)}")
        return finish(1)
    tables = q("SELECT TABLE_NAME, TABLE_TYPE, TABLE_COLLATION FROM information_schema.TABLES WHERE TABLE_SCHEMA = DATABASE()")
    base = [t for t, ty, _ in tables if ty == "BASE TABLE"]
    views = [t for t, ty, _ in tables if ty == "VIEW"]
    say("OK", f"{len(base)} tables, {len(views)} views" + (f": {', '.join(sorted(base))}" if base else " (empty database)"))
    for t, n in [("security", "securities"), ("price_daily", "daily prices")]:
        if t in base:
            say("", f"        {q(f'SELECT COUNT(*) FROM {t}')[0][0]:,} {n}")
    me = q("SELECT CURRENT_USER()")[0][0]
    for v, definer in q("SELECT TABLE_NAME, DEFINER FROM information_schema.VIEWS WHERE TABLE_SCHEMA = DATABASE()"):
        if definer != me:
            say("WARN", f"view {v} belongs to {definer}, not {me} - init-db can't replace it. As root:  DROP VIEW {dbname}.{v};")

    # 6. rights
    try:
        cur.execute("CREATE TABLE IF NOT EXISTS zz_dbcheck (id INT PRIMARY KEY, s VARCHAR(200)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4")
        cur.execute("CREATE OR REPLACE VIEW zz_dbcheck_v AS SELECT id FROM zz_dbcheck")
        cur.execute("DROP VIEW zz_dbcheck_v")
        cur.execute("DROP TABLE zz_dbcheck")
        say("OK", "can create and drop tables and views")
    except Exception as e:
        say("FAIL", f"create/drop test: {errinfo(e)}")
        try:
            cur.execute("DROP TABLE IF EXISTS zz_dbcheck")
        except Exception:
            pass

    # 7. schema, statement by statement (what market init-db runs)
    if not a.no_schema:
        schema = BASE / "db" / "schema.sql"
        if not schema.exists():
            say("WARN", f"{schema} not found - skipped schema check")
        else:
            text = re.sub(r"--[^\n]*", "", schema.read_text(encoding="utf-8"))
            stmts = [s.strip() for s in text.split(";") if s.strip()]
            bad = 0
            for s in stmts:
                name = " ".join(s.split()[:6])
                try:
                    cur.execute(s)
                    cn.commit()
                except Exception as e:
                    bad += 1
                    say("FAIL", f"{name} ...\n        {errinfo(e)}")
            say("OK" if not bad else "FAIL", f"schema.sql: {len(stmts) - bad} of {len(stmts)} statements ran")

    # 8. the market tool itself
    try:
        sys.path.insert(0, str(BASE))
        from db import conn as mconn
        with mconn.cursor(commit=False) as c2:
            c2.execute("SELECT 1")
            c2.fetchall()
        say("OK", "market's own db\\conn.py connects")
    except Exception as e:
        say("FAIL", f"market's db\\conn.py: {errinfo(e)}")
        if getattr(e, "errno", None) in (1273, 1115):
            say("", "        -> this db\\conn.py is the old one: copy the updated db\\conn.py to this PC")
    cn.close()
    return finish(0)


def finish(code):
    say("", "")
    say("", "all checks passed" if code == 0 and not any(l.startswith("[FAIL") for l in OUT)
        else "something failed - send dbcheck_report.txt")
    try:
        (BASE / "dbcheck_report.txt").write_text("\n".join(OUT) + "\n", encoding="utf-8")
        print(f"report saved to {BASE / 'dbcheck_report.txt'}")
    except Exception:
        pass
    return code


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        OUT.append(traceback.format_exc())
        print(traceback.format_exc())
        finish(1)
        sys.exit(1)
