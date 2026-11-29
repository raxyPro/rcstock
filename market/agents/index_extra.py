"""Price-only indices: every NSE equity index on the provider (Kite) that is not already tracked through
universe/indices.csv, plus India VIX and BSE SENSEX / BANKEX. No member lists - only the index's own price
series, which `market daily` downloads and `market bars` turns into weekly / monthly bars, SMAs and RSI.

Runs inside `market master` (so also in `market fetch` / `market all`). Rows live in table index_price;
an index that stops matching the rules below is set inactive (its prices are kept).
"""
import logging
from datetime import date

import settings
from db import conn as db

log = logging.getLogger("index_extra")

# NSE: everything except bond, ETF-NAV, leveraged / inverse, USD and dividend-point indices
NSE_SKIP_PREFIX = ("BHARATBOND", "NIFTY GS ", "HANGSENG")
NSE_SKIP_CONTAINS = (" INV", " LEV")
NSE_SKIP_EXACT = {"NIFTY50 USD", "NIFTY50 DIV POINT"}
BSE_ONLY = {"SENSEX", "BANKEX"}


def wanted(exchange, symbol):
    s = str(symbol).strip().upper()
    if exchange == "BSE":
        return s in BSE_ONLY
    if exchange != "NSE":
        return False
    if s in NSE_SKIP_EXACT or s.startswith(NSE_SKIP_PREFIX):
        return False
    return not any(x in s for x in NSE_SKIP_CONTAINS)


def refresh(provider):
    provider.connect()
    pid = db.provider_id(provider.code, provider.name, provider.adjusts_corp_actions)
    inst = provider.list_indices(("NSE", "BSE"))
    mapped = set(db.query_df("SELECT provider_token FROM security_map WHERE provider_id=%s", (pid,))
                 .provider_token.astype(str))
    import pandas as pd
    cfg = pd.read_csv(settings.INDICES_FILE, dtype=str).fillna("")
    col = f"{provider.code}_symbol"
    tracked = {str(v).strip().upper() for v in cfg.get(col, pd.Series(dtype=str)) if str(v).strip() not in ("", "-")}
    tracked |= {str(n).strip().upper() for n in cfg["name"]}
    tracked_ids = set(db.query_df("SELECT security_id FROM index_master WHERE security_id IS NOT NULL").security_id.astype(int))

    today = date.today()
    added = kept = 0
    keep_ids = set()
    with db.cursor() as cur:
        for r in inst.to_dict("records"):
            ex, sym, tok = str(r["provider_exchange"]), str(r["provider_symbol"]).strip(), str(r["provider_token"])
            if not wanted(ex, sym):
                continue
            cur.execute("SELECT security_id FROM security WHERE exchange=%s AND symbol=%s AND sec_type='INDEX'", (ex, sym.upper()))
            hit = cur.fetchone()
            sid = hit[0] if hit else None
            if sid in tracked_ids:
                continue                                   # already followed through indices.csv
            if sid is None and (tok in mapped or (ex == "NSE" and sym.upper() in tracked)):
                continue                                   # same index under its NSE name (indices.csv)
            if sid is None:
                name = str(r.get("name") or sym).strip() or sym
                cur.execute("INSERT INTO security (exchange, symbol, name, sec_type) VALUES (%s,%s,%s,'INDEX')",
                            (ex, sym.upper(), name))
                sid = cur.lastrowid
                added += 1
            else:
                kept += 1
            keep_ids.add(sid)
            cur.execute("""INSERT INTO index_price (security_id, provider_symbol, exchange, active, added_on)
                           VALUES (%s,%s,%s,1,%s) ON DUPLICATE KEY UPDATE provider_symbol=VALUES(provider_symbol),
                           exchange=VALUES(exchange), active=1""", (sid, sym, ex, today))
            db.upsert(cur, "security_map",
                      ["security_id", "provider_id", "provider_token", "provider_symbol", "provider_exchange"],
                      [(sid, pid, tok, sym, ex)], update_cols=["provider_token", "provider_symbol", "provider_exchange"])
        cur.execute("SELECT security_id FROM index_price WHERE active=1")
        gone = [x[0] for x in cur.fetchall() if x[0] not in keep_ids]
        for sid in gone:
            cur.execute("UPDATE index_price SET active=0 WHERE security_id=%s", (sid,))
    log.info("price-only indices: %d new, %d already there, %d set inactive (%d total active)",
             added, kept, len(gone), len(keep_ids))
    return added, len(keep_ids)
