"""Mutual fund schemes and NAVs.

  load_amfi()    AMFI NAVAll.txt -> every scheme into folio_mf_scheme (name, AMC, category, ISINs, latest NAV)
                 and the day's NAV into folio_mf_nav for schemes held in any portfolio.
  backfill()     for held schemes, NAV history from the first buy date (api.mfapi.in, free, no key).

Offline: put NAVAll.txt in folio/data and set OFFLINE=1 (or it is used when the download fails).
"""
import logging
import re
from datetime import date, datetime, timedelta

import requests

import fsettings
from db import conn            # market's db helpers (same rcstock database)

log = logging.getLogger("mf")
HEADERS = {"User-Agent": "Mozilla/5.0 (rcstock folio)"}


def _num(s):
    try:
        v = float(str(s).replace(",", "").strip())
        return v if v > 0 else None
    except ValueError:
        return None


def _isin(s):
    s = (s or "").strip().upper()
    return s if re.fullmatch(r"IN[A-Z0-9]{10}", s) else None


def parse_navall(text):
    """Rows: scheme_code, isin1, isin2, name, nav, date, amc, category."""
    rows, amc, category = [], None, None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("Scheme Code"):
            continue
        if ";" not in line:
            # section headers: "Open Ended Schemes(Equity Scheme - Mid Cap Fund)" then the AMC name
            m = re.match(r".*Schemes\s*\((.+)\)\s*$", line)
            if m:
                category = m.group(1).strip()
            else:
                amc = line
            continue
        p = [x.strip() for x in line.split(";")]
        if len(p) < 6 or not p[0].isdigit():
            continue
        try:
            d = datetime.strptime(p[5], "%d-%b-%Y").date()
        except ValueError:
            d = None
        rows.append((int(p[0]), _isin(p[1]), _isin(p[2]), p[3][:255], _num(p[4]), d, amc, category))
    return rows


def _held_codes(cur):
    cur.execute("SELECT DISTINCT scheme_code FROM folio_holding WHERE asset_type = 'MF' AND scheme_code IS NOT NULL")
    return {r[0] for r in cur.fetchall()}


def load_amfi(force_file=False):
    fsettings.DATA_DIR.mkdir(exist_ok=True)
    cache = fsettings.DATA_DIR / "NAVAll.txt"
    text = None
    if not (fsettings.OFFLINE or force_file):
        try:
            r = requests.get(fsettings.AMFI_NAV_URL, headers=HEADERS, timeout=60)
            r.raise_for_status()
            text = r.text
            cache.write_text(text, encoding="utf-8")
            log.info("downloaded AMFI NAV file (%d KB)", len(text) // 1024)
        except Exception as e:      # noqa: BLE001 - any network problem: fall back to the saved copy
            log.warning("AMFI download failed (%s) - using the saved copy", e)
    if text is None:
        if not cache.exists():
            raise RuntimeError(f"no AMFI NAV file: download failed and {cache} does not exist. "
                               f"Download {fsettings.AMFI_NAV_URL} in a browser and save it there.")
        text = cache.read_text(encoding="utf-8", errors="replace")
    rows = parse_navall(text)
    if not rows:
        raise RuntimeError("the AMFI file had no scheme rows - is it the NAVAll.txt text file?")
    today = date.today()
    with conn.cursor() as cur:
        conn.upsert(cur, "folio_mf_scheme",
                    ["scheme_code", "isin_growth", "isin_reinv", "name", "last_nav", "last_nav_date", "amc", "category", "last_seen"],
                    [r + (today,) for r in rows])
        held = _held_codes(cur)
        navs = [(r[0], r[5], r[4], "amfi") for r in rows if r[0] in held and r[4] and r[5]]
        conn.upsert(cur, "folio_mf_nav", ["scheme_code", "nav_date", "nav", "source"], navs, ["nav", "source"])
    log.info("%d schemes in the list, %d held scheme NAVs stored", len(rows), len(navs))
    return len(rows), len(navs)


def backfill(codes=None, days_before=10):
    """NAV history for held schemes, from a little before the first buy date."""
    with conn.cursor(commit=False) as cur:
        cur.execute("""SELECT h.scheme_code, MIN(h.buy_date), MIN(n.nav_date)
                       FROM folio_holding h LEFT JOIN folio_mf_nav n ON n.scheme_code = h.scheme_code AND n.source <> 'manual'
                       WHERE h.asset_type = 'MF' AND h.scheme_code IS NOT NULL GROUP BY h.scheme_code""")
        need = [(c, b) for c, b, first in cur.fetchall()
                if (codes is None or c in codes) and (first is None or first > b)]
    if not need:
        log.info("NAV history already covers every held fund")
        return 0
    if fsettings.OFFLINE:
        log.warning("OFFLINE=1 - skipping NAV history for %d fund(s)", len(need))
        return 0
    total = 0
    for code, first_buy in need:
        try:
            r = requests.get(fsettings.MFAPI_URL.format(code=code), headers=HEADERS, timeout=60)
            r.raise_for_status()
            js = r.json()
        except Exception as e:      # noqa: BLE001
            log.warning("scheme %s: history download failed (%s)", code, e)
            continue
        since = first_buy - timedelta(days=days_before)
        rows = []
        for x in js.get("data", []):
            try:
                d = datetime.strptime(x["date"], "%d-%m-%Y").date()
            except (KeyError, ValueError):
                continue
            nav = _num(x.get("nav"))
            if nav and d >= since:
                rows.append((code, d, nav, "mfapi"))
        meta = js.get("meta") or {}
        with conn.cursor() as cur:
            conn.upsert(cur, "folio_mf_nav", ["scheme_code", "nav_date", "nav", "source"], rows, ["nav", "source"])
            if meta.get("scheme_name"):
                cur.execute("""INSERT INTO folio_mf_scheme (scheme_code, name, amc, category, isin_growth, isin_reinv)
                               VALUES (%s,%s,%s,%s,%s,%s)
                               ON DUPLICATE KEY UPDATE amc = COALESCE(amc, VALUES(amc)), category = COALESCE(category, VALUES(category))""",
                            (code, meta["scheme_name"][:255], meta.get("fund_house"), meta.get("scheme_category"),
                             _isin(meta.get("isin_growth")), _isin(meta.get("isin_div_reinvestment"))))
        log.info("scheme %s: %d NAVs since %s", code, len(rows), since)
        total += len(rows)
    return total
