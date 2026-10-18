"""Daily price agent: backfill + daily delta with split/bonus detection.

backfill : full HISTORY_YEARS of daily candles for a security (replaces stored rows)
daily    : for each security re-fetch the last DELTA_LOOKBACK_DAYS and compare the overlap
           with stored closes.
             - all overlap closes match (within CA_TOLERANCE) -> upsert new rows only
             - any mismatch -> provider has re-adjusted history (split/bonus/correction)
                               -> record in corp_action and re-download full history
           securities never loaded are backfilled automatically.
full     : weekly safety net - re-download full history for everyone.
"""
import logging
import time
from datetime import date, datetime, timedelta

import pandas as pd

import settings
from db import conn as db
from providers.base import AuthError

log = logging.getLogger("prices")

PRICE_COLS = ["security_id", "trade_date", "open", "high", "low", "close", "volume", "provider_id", "fetched_at"]


def universe(provider_id, symbols=None, limit=None):
    sql = """SELECT u.security_id, u.symbol, u.sec_type, m.provider_token,
                    st.last_date, st.first_date
             FROM v_universe u
             JOIN security_map m ON m.security_id = u.security_id AND m.provider_id = %s
             LEFT JOIN sync_state st ON st.security_id = u.security_id AND st.provider_id = %s
             ORDER BY u.sec_type DESC, u.symbol"""
    df = db.query_df(sql, (provider_id, provider_id))
    if symbols:
        want = {s.strip().upper() for s in symbols}
        df = df[df.symbol.str.upper().isin(want)]
    if limit:
        df = df.head(limit)
    return df


def last_complete_day():
    """Don't store today's candle until the market has closed (15:30 IST + buffer)."""
    now = datetime.now()
    return now.date() if now.hour * 60 + now.minute >= 15 * 60 + 45 else now.date() - timedelta(days=1)


def _rows(sid, pid, df):
    now = datetime.now().replace(microsecond=0)
    return [(sid, r.trade_date, float(r.open), float(r.high), float(r.low), float(r.close),
             int(r.volume or 0), pid, now) for r in df.itertuples(index=False)]


def _save_state(cur, sid, pid, status, message=None, full=False):
    cur.execute("SELECT MIN(trade_date), MAX(trade_date), COUNT(*) FROM price_daily WHERE security_id=%s", (sid,))
    first, last, n = cur.fetchone()
    db.upsert(cur, "sync_state",
              ["security_id", "provider_id", "first_date", "last_date", "row_count",
               "last_full_sync" if full else "last_delta", "status", "message"],
              [(sid, pid, first, last, n, datetime.now().replace(microsecond=0), status, (message or "")[:500])])


def backfill_one(provider, pid, sec, reason="BACKFILL"):
    end = last_complete_day()
    start = end - timedelta(days=int(settings.HISTORY_YEARS * 365.25) + 5)
    df = provider.get_daily(sec.provider_token, start, end)
    with db.cursor() as cur:
        if df.empty:
            _save_state(cur, sec.security_id, pid, "NO_DATA", "provider returned no candles", full=True)
            return 0
        cur.execute("DELETE FROM price_daily WHERE security_id=%s", (sec.security_id,))
        n = db.upsert(cur, "price_daily", PRICE_COLS, _rows(sec.security_id, pid, df))
        _save_state(cur, sec.security_id, pid, "RESYNCED" if reason != "BACKFILL" else "OK",
                    f"{reason}: {n} rows {df.trade_date.min()}..{df.trade_date.max()}", full=True)
    return n


def delta_one(provider, pid, sec):
    """Returns ('delta', rows) or ('resync', rows)."""
    last = pd.to_datetime(sec.last_date).date()
    start = last - timedelta(days=settings.DELTA_LOOKBACK_DAYS)
    new = provider.get_daily(sec.provider_token, start, last_complete_day())
    if new.empty:
        with db.cursor() as cur:
            _save_state(cur, sec.security_id, pid, "OK", "no new candles")
        return "delta", 0

    old = db.query_df("SELECT trade_date, close FROM price_daily WHERE security_id=%s AND trade_date>=%s",
                      (int(sec.security_id), start))
    old["trade_date"] = pd.to_datetime(old["trade_date"]).dt.date
    if len(old):   # newest stored day may have been an intraday candle - don't use it as evidence
        old = old[old["trade_date"] < old["trade_date"].max()]
    both = new.merge(old, on="trade_date", suffixes=("", "_old"))
    both["ratio"] = both["close"].astype(float) / both["close_old"].astype(float)
    bad = both[(both["ratio"] - 1).abs() > settings.CA_TOLERANCE]

    if len(bad):
        factor = float(bad["ratio"].median())
        ca_type = "SPLIT_BONUS" if abs(factor - 1) > 0.05 else "CORRECTION"
        with db.cursor() as cur:
            cur.execute("""INSERT INTO corp_action (security_id, provider_id, detected_on, first_changed_date,
                                                    factor, ca_type, source, note)
                           VALUES (%s,%s,%s,%s,%s,%s,'DETECTED',%s)""",
                        (int(sec.security_id), pid, date.today(), bad["trade_date"].min(), round(factor, 8),
                         ca_type, f"{len(bad)}/{len(both)} overlap days changed; full history re-downloaded"))
        log.warning("%-14s %s detected (factor %.4f) -> re-downloading history", sec.symbol, ca_type, factor)
        return "resync", backfill_one(provider, pid, sec, reason=ca_type)

    with db.cursor() as cur:
        n = db.upsert(cur, "price_daily", PRICE_COLS, _rows(int(sec.security_id), pid, new))
        _save_state(cur, int(sec.security_id), pid, "OK", f"delta {start}..{new.trade_date.max()}")
    return "delta", n


def run(provider, mode="daily", symbols=None, limit=None, missing_only=False):
    """mode: daily | backfill | full"""
    provider.connect()
    pid = db.provider_id(provider.code, provider.name, provider.adjusts_corp_actions)
    secs = universe(pid, symbols, limit)
    if missing_only:
        secs = secs[secs.last_date.isna()]
    job_id = _job_start(f"prices-{mode}")
    stats = {"backfill": 0, "delta": 0, "resync": 0, "fail": 0, "rows": 0}
    t0, total = time.time(), len(secs)
    log.info("%s: %d securities (provider %s)", mode, total, provider.code)
    try:
        for i, sec in enumerate(secs.itertuples(index=False), 1):
            try:
                if mode in ("backfill", "full") or pd.isna(sec.last_date):
                    stats["rows"] += backfill_one(provider, pid, sec)
                    stats["backfill"] += 1
                else:
                    kind, n = delta_one(provider, pid, sec)
                    stats[kind] += 1
                    stats["rows"] += n
            except AuthError:
                raise
            except Exception as e:
                stats["fail"] += 1
                log.error("%-14s failed: %s", sec.symbol, e)
                with db.cursor() as cur:
                    _save_state(cur, int(sec.security_id), pid, "ERROR", str(e))
            if i % 25 == 0 or i == total:
                el = time.time() - t0
                log.info("  %d/%d  (%.0fs elapsed, ~%.0fs left)", i, total, el, el / i * (total - i))
    except AuthError as e:
        _job_end(job_id, "AUTH", stats, str(e))
        raise
    _job_end(job_id, "OK" if not stats["fail"] else "PARTIAL", stats)
    log.info("done: %s", stats)
    return stats


def _job_start(job):
    with db.cursor() as cur:
        cur.execute("INSERT INTO job_log (job, started_at, status) VALUES (%s, NOW(), 'RUNNING')", (job,))
        return cur.lastrowid


def _job_end(job_id, status, stats, note=None):
    ok = stats.get("backfill", 0) + stats.get("delta", 0) + stats.get("resync", 0)
    with db.cursor() as cur:
        cur.execute("""UPDATE job_log SET finished_at=NOW(), status=%s, items_ok=%s, items_fail=%s, note=%s
                       WHERE id=%s""", (status, ok, stats.get("fail", 0), (note or str(stats))[:1000], job_id))
