"""Load index list + constituents (NSE niftyindices.com) into the database.

For every active index in universe/indices.csv:
  1. get its constituent CSV: download -> discover link on index page -> file you placed
     in data/index_csv -> last cached copy
  2. upsert stocks into `security` (matched by ISIN first, then symbol; renames handled)
  3. open/close rows in `index_membership` (members that leave get valid_to, never deleted)
  4. create the index's own price series row (security, sec_type INDEX)
"""
import io
import logging
import re
from datetime import date, datetime

import pandas as pd

import settings
from db import conn as db

log = logging.getLogger("universe")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "text/csv,text/html,application/xhtml+xml,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.niftyindices.com/",
}


def _parse_csv(text):
    df = pd.read_csv(io.StringIO(text))
    names = {"company name": "name", "name": "name", "industry": "industry", "symbol": "symbol",
             "series": "series", "isin code": "isin", "isin": "isin"}
    df.columns = [names.get(str(c).strip().lower(), str(c).strip()) for c in df.columns]
    if "symbol" not in df.columns:
        raise ValueError("not a constituent file (no Symbol column)")
    for c in ("name", "industry", "series", "isin"):
        if c not in df.columns:
            df[c] = None
    for c in ("symbol", "name", "industry", "series", "isin"):
        df[c] = df[c].astype("string").str.strip()
    df = df[df["symbol"].notna() & (df["symbol"] != "")]
    return df[~df["symbol"].str.upper().str.startswith("DUMMY")]   # NSE placeholders before demergers


class Blocked(RuntimeError):
    """NSE refused us (403/429) - stop downloading for this run."""


_session = None
_last_call = 0.0
REQUEST_GAP = 1.5          # seconds between requests to niftyindices.com


def _http_get(url):
    import time
    import requests
    global _session, _last_call
    if _session is None:
        _session = requests.Session()
        _session.headers.update(HEADERS)
        try:                                   # pick up cookies like a browser would
            _session.get("https://www.niftyindices.com/", timeout=30)
        except Exception:
            pass
    wait = REQUEST_GAP - (time.time() - _last_call)
    if wait > 0:
        time.sleep(wait)
    _last_call = time.time()
    r = _session.get(url, timeout=30)
    if r.status_code in (401, 403, 429):
        raise Blocked(f"niftyindices.com refused the request ({r.status_code})")
    r.raise_for_status()
    return r.text


_blocked = False


def _cache_age_days(path):
    return (datetime.now() - datetime.fromtimestamp(path.stat().st_mtime)).days if path.exists() else None


def fetch_constituents(row, force=False):
    """Return (DataFrame, source) for one index row of indices.csv.

    Order: recent cached copy (< UNIVERSE_REFRESH_DAYS old) -> download -> discover the link on the
    index page -> a file you saved by hand in data/index_csv -> older cached copy.
    """
    global _blocked
    code = row["code"]
    fname = (row.get("constituent_file") or "").strip()
    page = (row.get("page_url") or "").strip()
    cache = settings.INDEX_CSV_DIR / f"{code}.csv"
    manual = settings.INDEX_CSV_DIR / fname if fname else None
    errors = []

    age = _cache_age_days(cache)
    if not force and age is not None and age < settings.UNIVERSE_REFRESH_DAYS:
        try:
            return _parse_csv(cache.read_text(encoding="utf-8-sig")), "cache"
        except Exception as e:
            errors.append(f"cache {cache.name}: {e}")

    if not settings.OFFLINE and not _blocked:
        try:
            if fname:
                try:
                    df = _parse_csv(_http_get(settings.NIFTYINDICES_BASE + fname))
                    cache.write_text(df.to_csv(index=False), encoding="utf-8")
                    return df, "download"
                except Blocked:
                    raise
                except Exception as e:
                    errors.append(f"download {fname}: {e}")
            if page:
                try:
                    m = re.search(r"IndexConstituent/+([^\"'\s>]+?\.csv)", _http_get(page), re.I)
                    if not m:
                        raise ValueError("no constituent link on page")
                    found = m.group(1)
                    df = _parse_csv(_http_get(settings.NIFTYINDICES_BASE + found))
                    cache.write_text(df.to_csv(index=False), encoding="utf-8")
                    if found != fname:
                        log.info("%s: constituent file is %s - update indices.csv to skip page lookup", code, found)
                    return df, "page"
                except Blocked:
                    raise
                except Exception as e:
                    errors.append(f"page lookup: {e}")
        except Blocked as e:
            _blocked = True
            log.warning("%s - using saved lists for the rest of this run. Try again later, or save the "
                        "CSVs by hand in %s", e, settings.INDEX_CSV_DIR)
            errors.append(str(e))

    newest = sorted([p for p in (manual, cache) if p is not None and p.exists()],
                    key=lambda p: p.stat().st_mtime, reverse=True)
    for cand in newest:
        try:
            df = _parse_csv(cand.read_text(encoding="utf-8-sig"))
            src = "manual" if cand == manual else "cache"
            if not settings.OFFLINE and (force or age is None or age >= settings.UNIVERSE_REFRESH_DAYS):
                log.info("%s: using saved list from %s", code, datetime.fromtimestamp(cand.stat().st_mtime).date())
            return df, src
        except Exception as e:
            errors.append(f"{cand.name}: {e}")
    raise RuntimeError("; ".join(errors) or "no saved list and downloads are off")


def _upsert_securities(cur, df):
    """Return {symbol: security_id} for the rows in df."""
    ids = {}
    for r in df.itertuples(index=False):
        sym, isin = str(r.symbol), (str(r.isin) if pd.notna(r.isin) else None)
        sid = None
        if isin:
            cur.execute("""SELECT security_id, symbol, exchange FROM security WHERE isin=%s AND sec_type='EQ'
                           ORDER BY exchange='NSE' DESC LIMIT 1""", (isin,))
            hit = cur.fetchone()
            if hit:
                sid = hit[0]
                if hit[2] != "NSE":      # was tracked as BSE-only (watchlist) and is now an NSE index member
                    cur.execute("SELECT 1 FROM security WHERE exchange='NSE' AND symbol=%s AND sec_type='EQ'", (sym,))
                    if not cur.fetchone():
                        cur.execute("UPDATE security SET exchange='NSE' WHERE security_id=%s", (sid,))
                elif hit[1] != sym:
                    log.info("symbol change %s -> %s (ISIN %s)", hit[1], sym, isin)
        if sid is None:
            cur.execute("SELECT security_id FROM security WHERE exchange='NSE' AND symbol=%s AND sec_type='EQ'", (sym,))
            hit = cur.fetchone()
            sid = hit[0] if hit else None
        vals = (sym, isin, _s(r.name), _s(r.series), _s(r.industry))
        if sid:
            cur.execute("""UPDATE security SET symbol=%s, isin=COALESCE(%s,isin), name=COALESCE(%s,name),
                           series=COALESCE(%s,series), industry=COALESCE(%s,industry), active=1
                           WHERE security_id=%s""", vals + (sid,))
        else:
            cur.execute("""INSERT INTO security (exchange, symbol, isin, name, series, industry, sec_type)
                           VALUES ('NSE',%s,%s,%s,%s,%s,'EQ')""", vals)
            sid = cur.lastrowid
        ids[sym] = sid
    return ids


def _s(v):
    return None if v is None or (isinstance(v, float) and pd.isna(v)) or pd.isna(v) else str(v)


def _index_security(cur, row, index_id):
    """The index's own price series. Named by NSE index name (broker independent)."""
    sym = str(row["name"]).strip().upper()
    cur.execute("SELECT security_id FROM index_master WHERE index_id=%s", (index_id,))
    sid = cur.fetchone()[0]
    if sid:                                   # keep the existing row, just normalise its name
        cur.execute("SELECT security_id FROM security WHERE exchange='NSE' AND symbol=%s AND sec_type='INDEX'", (sym,))
        clash = cur.fetchone()
        if not clash or clash[0] == sid:
            cur.execute("UPDATE security SET symbol=%s, name=%s WHERE security_id=%s", (sym, row["name"], sid))
            return sid
        return clash[0]
    cur.execute("SELECT security_id FROM security WHERE exchange='NSE' AND symbol=%s AND sec_type='INDEX'", (sym,))
    hit = cur.fetchone()
    if hit:
        return hit[0]
    cur.execute("INSERT INTO security (exchange, symbol, name, sec_type) VALUES ('NSE',%s,%s,'INDEX')",
                (sym, row["name"]))
    return cur.lastrowid


def sync_universe(only=None, force=False):
    today = date.today()
    idx = pd.read_csv(settings.INDICES_FILE, dtype=str).fillna("")
    ok = fail = 0
    for row in idx.to_dict("records"):
        code = row["code"]
        if only and code not in only:
            continue
        active = row.get("active", "1") != "0"
        with db.cursor() as cur:
            cur.execute("""INSERT INTO index_master (code, name, category, constituent_file, page_url, active)
                           VALUES (%s,%s,%s,%s,%s,%s)
                           ON DUPLICATE KEY UPDATE name=VALUES(name), category=VALUES(category),
                             constituent_file=VALUES(constituent_file), page_url=VALUES(page_url),
                             active=VALUES(active)""",
                        (code, row["name"], row["category"], row["constituent_file"] or None,
                         row["page_url"] or None, int(active)))
            cur.execute("SELECT index_id FROM index_master WHERE code=%s", (code,))
            index_id = cur.fetchone()[0]
            cur.execute("UPDATE index_master SET security_id=%s WHERE index_id=%s", (_index_security(cur, row, index_id), index_id))
        if not active:
            continue
        try:
            df, src = fetch_constituents(row, force)
        except Exception as e:
            log.error("%-18s FAILED: %s", code, e)
            fail += 1
            continue
        with db.cursor() as cur:
            ids = _upsert_securities(cur, df)
            new = set(ids.values())
            cur.execute("SELECT security_id FROM index_membership WHERE index_id=%s AND valid_to IS NULL", (index_id,))
            cur_members = {r[0] for r in cur.fetchall()}
            joined, left = new - cur_members, cur_members - new
            db.upsert(cur, "index_membership", ["index_id", "security_id", "valid_from"],
                      [(index_id, s, today) for s in joined], update_cols=[])
            for s in left:
                cur.execute("""UPDATE index_membership SET valid_to=%s
                               WHERE index_id=%s AND security_id=%s AND valid_to IS NULL""", (today, index_id, s))
            cur.execute("""UPDATE index_master SET members_count=%s, last_refreshed=NOW(), refresh_source=%s
                           WHERE index_id=%s""", (len(new), src, index_id))
        ok += 1
        note = f" (+{len(joined)} joined, -{len(left)} left)" if cur_members else ""
        log.info("%-18s %3d members via %s%s", code, len(new), src, note)
    return ok, fail
