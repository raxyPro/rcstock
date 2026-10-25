"""rcstock folio - client portfolios on top of the market module.

    folio init-db      create the folio_* tables in the rcstock database (safe to re-run)
    folio web          start the folio pages at http://localhost:8086
    folio mf           load the AMFI fund list + latest NAVs, then NAV history for funds you hold
    folio sync         put every held stock in market's "Portfolio holdings" watchlist (FOLIO)
    folio status       clients, portfolios, holdings and what is waiting for prices / NAVs

Prices, bars, indicators and scans for held stocks come from market: they join market's
universe through the FOLIO watchlist, so `market all` keeps them up to date.
"""
import argparse
import logging
import re
import sys
from datetime import date

import fsettings                     # puts market/ on sys.path
from db import conn                  # market's db helpers -> same rcstock database

SCHEMA_FILE = fsettings.BASE_DIR / "db" / "schema.sql"
FOLIO_LIST = ("FOLIO", "Portfolio holdings")


def setup_logging():
    fsettings.LOG_DIR.mkdir(exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)-7s %(name)-6s %(message)s", "%H:%M:%S")
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    fh = logging.FileHandler(fsettings.LOG_DIR / f"folio_{date.today():%Y%m%d}.log", encoding="utf-8")
    fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(name)-6s %(message)s"))
    root.addHandler(sh)
    root.addHandler(fh)
    logging.getLogger("mysql.connector").setLevel(logging.WARNING)


def init_db():
    text = re.sub(r"--[^\n]*", "", SCHEMA_FILE.read_text(encoding="utf-8"))
    stmts = [s.strip() for s in text.split(";") if s.strip()]
    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'security'")
        if not cur.fetchone()[0]:
            raise RuntimeError("the market tables are missing in this database - run `market init-db` first")
        for s in stmts:
            cur.execute(s)
    return len(stmts)


def sync_watchlist():
    """Held stocks -> FOLIO watchlist (added / re-added); stocks no longer held are marked removed."""
    today = date.today()
    with conn.cursor() as cur:
        cur.execute("SELECT watchlist_id FROM watchlist WHERE code = %s", (FOLIO_LIST[0],))
        r = cur.fetchone()
        if r:
            wid = r[0]
            cur.execute("UPDATE watchlist SET active = 1 WHERE watchlist_id = %s", (wid,))
        else:
            cur.execute("""INSERT INTO watchlist (code, name, kind, notes) VALUES (%s, %s, 'MANUAL',
                           'Filled by folio: every stock held in a portfolio')""", FOLIO_LIST)
            wid = cur.lastrowid
        cur.execute("""SELECT DISTINCT h.security_id FROM folio_holding h JOIN folio_portfolio p USING (portfolio_id)
                       WHERE h.asset_type = 'EQ' AND h.security_id IS NOT NULL""")
        held = {x[0] for x in cur.fetchall()}
        cur.execute("SELECT security_id, removed_on FROM watchlist_item WHERE watchlist_id = %s", (wid,))
        cur_items = {s: rm for s, rm in cur.fetchall()}
        added = removed = 0
        for sid in held:
            if sid not in cur_items:
                cur.execute("""INSERT INTO watchlist_item (watchlist_id, security_id, added_on, added_via)
                               VALUES (%s, %s, %s, 'rule')""", (wid, sid, today))
                added += 1
            elif cur_items[sid] is not None:
                cur.execute("UPDATE watchlist_item SET removed_on = NULL, added_on = %s WHERE watchlist_id = %s AND security_id = %s",
                            (today, wid, sid))
                added += 1
        for sid, rm in cur_items.items():
            if sid not in held and rm is None:
                cur.execute("UPDATE watchlist_item SET removed_on = %s WHERE watchlist_id = %s AND security_id = %s",
                            (today, wid, sid))
                removed += 1
    return len(held), added, removed


def status():
    q = conn.query_df
    print(q("""SELECT c.name AS client, c.relation, COUNT(DISTINCT p.portfolio_id) AS portfolios, COUNT(h.holding_id) AS lots
               FROM folio_client c LEFT JOIN folio_portfolio p ON p.client_id = c.client_id AND p.active = 1
               LEFT JOIN folio_holding h ON h.portfolio_id = p.portfolio_id
               WHERE c.active = 1 GROUP BY c.client_id ORDER BY c.name""").to_string(index=False))
    waiting = q("""SELECT DISTINCT s.exchange, s.symbol FROM folio_holding h JOIN security s USING (security_id)
                   WHERE h.asset_type = 'EQ' AND NOT EXISTS (SELECT 1 FROM price_daily p WHERE p.security_id = h.security_id)""")
    if len(waiting):
        print("\nStocks waiting for prices (run `market all`):", ", ".join(f"{a}:{b}" for a, b in waiting.values))
    nonav = q("""SELECT DISTINCT h.scheme_code FROM folio_holding h
                 WHERE h.asset_type = 'MF' AND NOT EXISTS (SELECT 1 FROM folio_mf_nav n WHERE n.scheme_code = h.scheme_code)""")
    if len(nonav):
        print("Funds without NAVs (run `folio mf`):", ", ".join(str(x) for x in nonav["scheme_code"]))


def run_web(port, log):
    import shutil
    import subprocess
    import webbrowser
    php = shutil.which("php")
    if not php:
        log.error("php not found on PATH - install PHP 8 or add its folder to PATH")
        return 4
    web = fsettings.BASE_DIR / "web"
    url = f"http://localhost:{port}/"
    log.info("folio at %s  (Ctrl+C to stop)", url)
    try:
        webbrowser.open(url)
    except Exception:       # noqa: BLE001
        pass
    try:
        return subprocess.call([php, "-S", f"localhost:{port}", "-t", str(web)])
    except KeyboardInterrupt:
        return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="folio", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["init-db", "web", "mf", "sync", "status"])
    ap.add_argument("--port", type=int, default=fsettings.WEB_PORT, help="web: port (default 8086)")
    ap.add_argument("--history", action="store_true", help="mf: only fetch NAV history for held funds")
    ap.add_argument("--file", action="store_true", help="mf: use folio/data/NAVAll.txt, don't download")
    a = ap.parse_args(argv)
    setup_logging()
    log = logging.getLogger("folio")
    try:
        if a.command == "init-db":
            n = init_db()
            log.info("folio tables ready (%d statements)", n)
            return 0
        if a.command == "web":
            return run_web(a.port, log)
        if a.command == "sync":
            held, added, removed = sync_watchlist()
            log.info("FOLIO watchlist: %d held stocks, %d added, %d removed. `market all` loads their prices.", held, added, removed)
            return 0
        if a.command == "mf":
            import mfnav
            if not a.history:
                mfnav.load_amfi(force_file=a.file)
            mfnav.backfill()
            return 0
        if a.command == "status":
            status()
            return 0
    except RuntimeError as e:
        log.error("%s", e)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
