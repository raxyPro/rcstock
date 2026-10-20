"""Watchlists. Every stock in an active watchlist is part of the universe, so `market all` loads its prices,
builds its bars and indicators and scans it like an index member.

Kinds
  MANUAL  you add and remove stocks (CLI, the Watchlists page, or by searching in the dashboard)
  IPO     filled automatically: stocks listed on NSE in the last N years (from NSE's listing dates),
          recalculated by `market master`; stocks that get older than N years leave the list

The dashboard search adds a stock it doesn't track yet to the list SEARCHED ("My searches").

A symbol can be given as TCS, NSE:TCS, BSE:SCRIPID or a BSE scrip code (543210).
"""
import logging
from datetime import date

import pandas as pd

from db import conn as db

log = logging.getLogger("watch")

SEARCHED = ("SEARCHED", "My searches")


# ---------------------------------------------------------------- lists
def get_list(cur, code):
    cur.execute("""SELECT watchlist_id, code, name, kind, ipo_years, ipo_sme FROM watchlist
                   WHERE code=%s AND active=1""", (code.upper(),))
    r = cur.fetchone()
    return None if not r else dict(zip(["id", "code", "name", "kind", "ipo_years", "ipo_sme"], r))


def ensure_list(cur, code, name, kind="MANUAL", years=None, sme=False, notes=None):
    code = clean_code(code)
    cur.execute("SELECT watchlist_id FROM watchlist WHERE code=%s", (code,))
    r = cur.fetchone()
    if r:
        cur.execute("""UPDATE watchlist SET name=%s, kind=%s, ipo_years=%s, ipo_sme=%s,
                       notes=COALESCE(%s, notes), active=1 WHERE watchlist_id=%s""",
                    (name, kind, years, int(bool(sme)), notes, r[0]))
        return r[0]
    cur.execute("""INSERT INTO watchlist (code, name, kind, ipo_years, ipo_sme, notes)
                   VALUES (%s,%s,%s,%s,%s,%s)""", (code, name, kind, years, int(bool(sme)), notes))
    return cur.lastrowid


def clean_code(code):
    import re
    c = re.sub(r"[^A-Z0-9_]", "", str(code).upper())[:30]
    if not c:
        raise ValueError(f"'{code}' is not a usable list code - use letters and digits, e.g. IPO3Y")
    return c


def create(code, name=None, kind="MANUAL", years=None, sme=False):
    with db.cursor() as cur:
        wid = ensure_list(cur, code, name or code, kind, years, sme)
    if kind == "IPO":
        refresh_rules(code)
    return wid


def drop(code):
    with db.cursor() as cur:
        wl = get_list(cur, code)
        if not wl:
            raise LookupError(f"no watchlist {code}")
        cur.execute("DELETE FROM watchlist_item WHERE watchlist_id=%s", (wl["id"],))
        cur.execute("DELETE FROM watchlist WHERE watchlist_id=%s", (wl["id"],))


# ---------------------------------------------------------------- securities
def security_from_listing(cur, exchange, symbol, isin=None, name=None, series=None, industry=None):
    """security_id for a listed stock, creating the security row if needed. One company = one row (ISIN)."""
    if isin:
        cur.execute("""SELECT security_id, exchange FROM security WHERE isin=%s AND sec_type='EQ'
                       ORDER BY exchange='NSE' DESC LIMIT 1""", (isin,))
        r = cur.fetchone()
        if r:
            if r[1] != exchange and exchange == "NSE":       # BSE-only stock that has since listed on NSE
                cur.execute("SELECT 1 FROM security WHERE exchange='NSE' AND symbol=%s AND sec_type='EQ'", (symbol,))
                if not cur.fetchone():
                    cur.execute("UPDATE security SET exchange='NSE', symbol=%s, series=%s WHERE security_id=%s",
                                (symbol, series, r[0]))
                    log.info("%s now trades on NSE as %s", isin, symbol)
            return r[0]
    cur.execute("SELECT security_id FROM security WHERE exchange=%s AND symbol=%s AND sec_type='EQ'", (exchange, symbol))
    r = cur.fetchone()
    if r:
        cur.execute("""UPDATE security SET isin=COALESCE(isin,%s), name=COALESCE(name,%s), series=COALESCE(series,%s),
                       industry=COALESCE(industry,%s) WHERE security_id=%s""", (isin, name, series, industry, r[0]))
        return r[0]
    cur.execute("""INSERT INTO security (exchange, symbol, isin, name, series, industry, sec_type)
                   VALUES (%s,%s,%s,%s,%s,%s,'EQ')""", (exchange, symbol, isin, name, series, industry))
    return cur.lastrowid


def resolve(cur, token):
    """'TCS' | 'NSE:TCS' | 'BSE:XYZ' | '543210' -> (security_id, 'EXCH:SYMBOL'). Raises LookupError."""
    t = str(token).strip().upper()
    exch = None
    if ":" in t:
        exch, t = [x.strip() for x in t.split(":", 1)]
        if exch not in ("NSE", "BSE"):
            raise LookupError(f"{token}: exchange must be NSE or BSE")
    if not t:
        raise LookupError(f"{token}: empty symbol")
    # 1. already a security
    for ex in ([exch] if exch else ["NSE", "BSE"]):
        cur.execute("SELECT security_id FROM security WHERE exchange=%s AND symbol=%s AND sec_type='EQ'", (ex, t))
        r = cur.fetchone()
        if r:
            return r[0], f"{ex}:{t}"
    # 2. NSE listing (main board or SME)
    if exch in (None, "NSE"):
        cur.execute("SELECT symbol, isin, name, series, industry FROM listing WHERE exchange='NSE' AND symbol=%s", (t,))
        r = cur.fetchone()
        if r:
            return security_from_listing(cur, "NSE", *r), f"NSE:{t}"
    # 3. BSE listing by scrip id or scrip code; a BSE twin of an NSE stock resolves to the NSE row
    if exch in (None, "BSE"):
        cur.execute("""SELECT symbol, isin, name, industry, on_nse FROM listing WHERE exchange='BSE'
                       AND (symbol=%s OR scrip_code=%s) ORDER BY symbol=%s DESC LIMIT 1""", (t, t, t))
        r = cur.fetchone()
        if r:
            sym, isin, name, industry, on_nse = r
            if on_nse and isin:
                cur.execute("SELECT symbol, isin, name, series, industry FROM listing WHERE exchange='NSE' AND isin=%s",
                            (isin,))
                n = cur.fetchone()
                if n:
                    return security_from_listing(cur, "NSE", *n), f"NSE:{n[0]}"
            return security_from_listing(cur, "BSE", sym, isin, name, None, industry), f"BSE:{sym}"
    hint = "" if db.scalar("SELECT COUNT(*) FROM listing") else " (run  market master  to load the full NSE/BSE list)"
    raise LookupError(f"{token}: not found on NSE or BSE{hint}")


# ---------------------------------------------------------------- members
def _put(cur, wid, sid, via, note=None, today=None):
    """Add or re-activate one stock. Returns True if it was not in the list."""
    today = today or date.today()
    cur.execute("SELECT removed_on FROM watchlist_item WHERE watchlist_id=%s AND security_id=%s", (wid, sid))
    r = cur.fetchone()
    if r is None:
        cur.execute("""INSERT INTO watchlist_item (watchlist_id, security_id, added_on, added_via, note)
                       VALUES (%s,%s,%s,%s,%s)""", (wid, sid, today, via, note))
        return True
    if r[0] is not None:
        cur.execute("""UPDATE watchlist_item SET removed_on=NULL, added_on=%s, added_via=%s
                       WHERE watchlist_id=%s AND security_id=%s""", (today, via, wid, sid))
        return True
    return False


def add(code, tokens, via="cli", name=None):
    """Add stocks to a manual list (created if missing). Returns (added, already, not_found)."""
    added, already, missing = [], [], []
    with db.cursor() as cur:
        wl = get_list(cur, code)
        if wl and wl["kind"] != "MANUAL":
            raise ValueError(f"{wl['code']} is filled automatically ({wl['kind']}); add stocks to a manual list")
        wid = wl["id"] if wl else ensure_list(cur, code, name or (SEARCHED[1] if code.upper() == SEARCHED[0] else code))
        for tok in tokens:
            try:
                sid, label = resolve(cur, tok)
            except LookupError as e:
                missing.append(str(e))
                continue
            (added if _put(cur, wid, sid, via) else already).append(label)
    return added, already, missing


def remove(code, tokens):
    gone, missing = [], []
    with db.cursor() as cur:
        wl = get_list(cur, code)
        if not wl:
            raise LookupError(f"no watchlist {code}")
        for tok in tokens:
            t = str(tok).strip().upper().split(":")[-1]
            cur.execute("""UPDATE watchlist_item w JOIN security s USING (security_id)
                           SET w.removed_on=%s WHERE w.watchlist_id=%s AND s.symbol=%s AND w.removed_on IS NULL""",
                        (date.today(), wl["id"], t))
            (gone if cur.rowcount else missing).append(t)
    return gone, missing


def _years_ago(d, years):
    try:
        return d.replace(year=d.year - years)
    except ValueError:                 # 29 Feb
        return d.replace(year=d.year - years, day=28)


def fill_ipo(cur, wl, today=None):
    """Members = NSE stocks listed within ipo_years (main board, plus SME if ipo_sme). Returns (n, joined, left)."""
    from agents.listings import current_cutoff
    today = today or date.today()
    since = _years_ago(today, int(wl["ipo_years"] or 3))
    boards = ["MAIN", "SME"] if wl["ipo_sme"] else ["MAIN"]
    rows = []
    for board in boards:
        cut = current_cutoff(cur, "NSE", board)
        if cut is None:
            if board == "MAIN":
                log.warning("%s: no NSE list loaded yet - run  market master", wl["code"])
                return None
            continue
        cur.execute("""SELECT symbol, isin, name, series, industry FROM listing
                       WHERE exchange='NSE' AND board=%s AND listing_date >= %s AND last_seen >= %s""",
                    (board, since, cut))
        rows += cur.fetchall()
    want = {security_from_listing(cur, "NSE", *r) for r in rows}
    cur.execute("SELECT security_id FROM watchlist_item WHERE watchlist_id=%s AND removed_on IS NULL", (wl["id"],))
    have = {r[0] for r in cur.fetchall()}
    joined = sum(_put(cur, wl["id"], sid, "rule", today=today) for sid in want - have)
    left = have - want
    cur.executemany("UPDATE watchlist_item SET removed_on=%s WHERE watchlist_id=%s AND security_id=%s",
                    [(today, wl["id"], s) for s in left])
    cur.execute("UPDATE watchlist SET refreshed_at=NOW() WHERE watchlist_id=%s", (wl["id"],))
    return len(want), joined, len(left)


def refresh_rules(only=None):
    """Recalculate IPO lists from the stored NSE listing dates."""
    with db.cursor() as cur:
        cur.execute("SELECT code FROM watchlist WHERE kind='IPO' AND active=1" + (" AND code=%s" if only else ""),
                    (only.upper(),) if only else ())
        for (code,) in cur.fetchall():
            wl = get_list(cur, code)
            res = fill_ipo(cur, wl)
            if res:
                n, joined, left = res
                log.info("watchlist %-12s %4d stocks listed in the last %d years%s (+%d joined, -%d left)",
                         code, n, wl["ipo_years"], " incl. SME" if wl["ipo_sme"] else "", joined, left)


# ---------------------------------------------------------------- reports
def summary():
    return db.query_df("""
        SELECT l.code, l.name, l.kind,
               CASE WHEN l.kind='IPO' THEN CONCAT('listed in last ', l.ipo_years, 'y', IF(l.ipo_sme, ' incl. SME', ''))
                    ELSE '' END AS rule,
               COUNT(w.security_id) AS stocks,
               CAST(COALESCE(SUM(w.security_id IS NOT NULL AND st.last_date IS NULL), 0) AS SIGNED) AS waiting_for_prices
        FROM watchlist l
        LEFT JOIN watchlist_item w ON w.watchlist_id = l.watchlist_id AND w.removed_on IS NULL
        LEFT JOIN sync_state st ON st.security_id = w.security_id
        WHERE l.active = 1 GROUP BY l.watchlist_id ORDER BY l.kind, l.code""")


def members(code):
    return db.query_df("""
        SELECT s.exchange, s.symbol, s.name, w.added_on, w.added_via, li.listing_date,
               st.last_date AS prices_to
        FROM watchlist l JOIN watchlist_item w ON w.watchlist_id = l.watchlist_id AND w.removed_on IS NULL
        JOIN security s ON s.security_id = w.security_id
        LEFT JOIN listing li ON li.exchange = s.exchange AND li.symbol = s.symbol
        LEFT JOIN sync_state st ON st.security_id = s.security_id
        WHERE l.code = %s ORDER BY COALESCE(li.listing_date, w.added_on) DESC, s.symbol""", (code.upper(),))


def cli(args, years=None, sme=False, code=None):
    """market watch [list | show CODE | new CODE "Name" | add CODE SYMS | remove CODE SYMS | drop CODE | ipo]"""
    pd.set_option("display.width", 200)
    pd.set_option("display.max_rows", 500)
    act = (args[0].lower() if args else "list")
    rest = args[1:]
    split = lambda xs: [t for x in xs for t in x.replace(";", ",").split(",") if t.strip()]  # noqa: E731
    if act == "list":
        s = summary()
        print(s.to_string(index=False) if len(s) else "no watchlists yet - e.g.  market watch ipo --years 3")
    elif act == "show":
        if not rest:
            raise SystemExit("usage: market watch show CODE")
        m = members(rest[0])
        print(m.to_string(index=False) if len(m) else f"{rest[0].upper()}: empty or no such list")
    elif act == "new":
        if not rest:
            raise SystemExit('usage: market watch new CODE "Name"')
        create(rest[0], " ".join(rest[1:]) or rest[0])
        print(f"watchlist {clean_code(rest[0])} created - add stocks:  market watch add {clean_code(rest[0])} TCS,INFY")
    elif act in ("add", "remove"):
        if len(rest) < 2:
            raise SystemExit(f"usage: market watch {act} CODE SYMBOL[,SYMBOL...]")
        if act == "add":
            a, al, miss = add(rest[0], split(rest[1:]))
            print(f"added {len(a)}: {', '.join(a) or '-'}" + (f"\nalready in the list: {', '.join(al)}" if al else ""))
            for m in miss:
                print("not found:", m)
            if a:
                print("prices load with the next  market all  (or now:  market watch load)")
        else:
            g, miss = remove(rest[0], split(rest[1:]))
            print(f"removed {len(g)}: {', '.join(g) or '-'}" + (f"\nnot in the list: {', '.join(miss)}" if miss else ""))
    elif act == "drop":
        if not rest:
            raise SystemExit("usage: market watch drop CODE")
        drop(rest[0])
        print(f"watchlist {rest[0].upper()} deleted (prices already loaded stay in the database)")
    elif act == "ipo":
        y = years or 3
        c = clean_code(code or (f"SMEIPO{y}Y" if sme else f"IPO{y}Y"))
        nm = f"IPOs, last {y} years" + (" (incl. SME)" if sme else "")
        create(c, nm, "IPO", y, sme)
        print(f"watchlist {c}: {nm} - refreshed by  market master  (part of  market all)")
    else:
        raise SystemExit(f"unknown watch action '{act}' - use list, show, new, add, remove, drop, ipo, load")
