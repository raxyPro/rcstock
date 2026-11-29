"""Write dumpdb.md: every table and view in the database, with columns, keys,
row counts, value lists and sample rows, plus a query guide for front-end work.

    market dumpdb                 -> market/dumpdb.md
    market dumpdb --out x.md --rows 5
"""
import logging
from datetime import date, datetime, timedelta
from decimal import Decimal

import settings
from db import conn as db

log = logging.getLogger("dumpdb")

ABOUT = {
    "security": "Master list of stocks (sec_type EQ) and indices (sec_type INDEX). security_id is the key used everywhere.",
    "provider": "Data sources (brokers). Only security_map holds broker-specific ids.",
    "security_map": "security_id -> the provider's instrument id/symbol. Not needed by a front end.",
    "price_daily": "Daily OHLCV candles, split/bonus adjusted. One row per security per trading day.",
    "price_weekly": "Weekly bars (Mon-Fri), keyed by the Monday. is_partial=1 for the running week.",
    "price_monthly": "Monthly bars, keyed by the 1st. is_partial=1 for the running month.",
    "indicator_daily": "Daily SMA 20/50/100/200 and RSI(14), same key as price_daily.",
    "indicator_weekly": "Weekly SMA 20/50/100 and RSI(14), same key as price_weekly.",
    "indicator_monthly": "Monthly SMA 20/50 and RSI(14), same key as price_monthly.",
    "candle_pattern": "Candlestick patterns found, one row per pattern per bar. timeframe D/W/M; bar_date = trade_date / week_start / month_start.",
    "corp_action": "Splits / bonuses / corrections detected by the daily job (history was re-downloaded).",
    "index_price": "Price-only indices from the Kite index list (India VIX, Nifty Next 50, SENSEX ...): no member lists, just the index price series; added by market master.",
    "index_master": "Indices: Nifty 50, Nifty 500 and NSE sectoral indices. security_id = the index's own price series (NULL price if the provider has none).",
    "index_membership": "Which stocks are in which index. valid_to NULL = current member; members that leave keep their row with valid_to set.",
    "sync_state": "Per-security load status (first/last date loaded). Operational.",
    "build_state": "Per-security/timeframe last bar built for indicators. Operational.",
    "job_log": "History of job runs. Operational.",
    "scan_definition": "The deal scanners: code, priority 1-6, timeframe, name and rule text.",
    "scan_result": "Stocks that matched a scan on scan_date (evaluated as of that day). details = JSON with the triggering values.",
    "scan_run": "One row per scanned day: when it ran, stocks scanned, hits.",
    "v_scan_results": "scan_result + scan name / priority + symbol / industry.",
    "v_universe": "Everything the jobs load and scan: current members of active indices, the indices themselves and stocks in active watchlists. exchange = NSE, or BSE for BSE-only stocks.",
    "listing": "Every listed stock: NSE main board, NSE SME and BSE (from the exchanges' own lists, refreshed by market master). Used for search and IPO lists. BSE rows with on_nse=1 are the same company as an NSE row (the NSE row is used). last_seen older than the newest = no longer listed.",
    "watchlist": "Watchlists. kind MANUAL = stocks you pick; IPO = all NSE stocks listed within ipo_years (ipo_sme=1 adds SME), recalculated by market master. code SEARCHED = 'My searches', filled by the dashboard search.",
    "fno_stock": "Stocks with futures & options on NSE and their lot size (Kite F&O contracts or NSE fo_mktlots.csv), refreshed by market master. last_seen older than the newest = no longer in F&O.",
    "stock_note": "Your notes per stock, written on the stock page.",
    "journal_trade": "Your trades from the dashboard: PLANNED (waiting for the entry day open), OPEN, CLOSED, CANCELLED. qty = FLOOR(amount / entry_price).",
    "journal_event": "History of every trade: PLAN, OPEN, ADJUST (stop loss / target moved), NOTE, CLOSE, CANCEL.",
    "sma_cross_run": "Saved 50 SMA cross analyses (Reports > 50 SMA cross trades): one row per stock and data date, summary per timeframe as JSON.",
    "sma_cross_trade": "Trades of each saved 50 SMA cross analysis: tf D/W/M, entry on the bullish cross close, exit on the bearish cross close (NULL = running), return, best/worst, entry conditions.",
    "watchlist_item": "Stocks in each watchlist. removed_on NULL = in the list now. Stocks in an active list are part of v_universe.",
    "v_daily_ind": "price_daily + security + indicator_daily + % distance from each SMA.",
    "v_weekly_ind": "price_weekly + indicators + % distance from each SMA.",
    "v_monthly_ind": "price_monthly + indicators + % distance from each SMA.",
    "v_candle_patterns": "candle_pattern with symbol / industry.",
}
# small categorical columns worth listing their values
VALUES = [("security", "sec_type"), ("security", "industry"), ("index_master", "category"),
          ("candle_pattern", "timeframe"), ("candle_pattern", "direction"), ("candle_pattern", "pattern"),
          ("corp_action", "ca_type"), ("sync_state", "status"), ("scan_result", "scan_code"),
          ("security", "exchange"), ("listing", "exchange"), ("listing", "board"), ("watchlist", "kind"),
          ("watchlist_item", "added_via")]
OPERATIONAL = {"sync_state", "build_state", "job_log", "provider", "security_map"}

GUIDE = """
## Front-end guide

**Keys.** Join everything on `security_id`. Dates are `DATE` (no time). Daily data uses `trade_date`,
weekly `week_start` (Monday), monthly `month_start` (1st of month).

**Prices are adjusted** for splits/bonuses, so % changes across any range are valid. A stock's history
can be rewritten when a corporate action is detected (see `corp_action`) - don't cache old prices forever.

**Trading calendar.** A trading day is any `trade_date` in `price_daily`. "Previous trading day" of D is
`SELECT MAX(trade_date) FROM price_daily WHERE trade_date < D`. N sessions back:
`SELECT DISTINCT trade_date FROM price_daily WHERE trade_date < D ORDER BY trade_date DESC LIMIT 1 OFFSET N-1`.

**Partial bars.** The latest week/month has `is_partial = 1` until it closes; its indicators and
patterns can still change.

**Index members** come from today's NSE lists (`valid_to IS NULL`). History of membership only exists
from the date this system started, so past snapshots use today's members.

**Indices without a price.** Some sectoral indices have no price from the provider (their
`index_master.security_id` has no rows in `price_daily`). Use the members' average change instead.

### Recipes

Snapshot of every stock on day D vs base day B (gainers / losers / breadth):
```sql
SELECT s.symbol, s.name, s.industry, c.close, b.close AS base_close,
       ROUND((c.close / b.close - 1) * 100, 2) AS chg_pct, c.volume, i.rsi14, i.sma50, i.sma200
FROM security s
JOIN price_daily c ON c.security_id = s.security_id AND c.trade_date = :d
JOIN price_daily b ON b.security_id = s.security_id AND b.trade_date = :b
LEFT JOIN indicator_daily i ON i.security_id = s.security_id AND i.trade_date = :d
WHERE s.sec_type = 'EQ'
  AND s.security_id IN (SELECT security_id FROM index_membership m
                        JOIN index_master x USING (index_id)
                        WHERE x.code = 'NIFTY500' AND m.valid_to IS NULL)
ORDER BY chg_pct DESC;
```

Sector performance on day D (equal-weight average of members):
```sql
SELECT x.code, x.name, COUNT(*) AS members,
       ROUND(AVG((c.close / b.close - 1) * 100), 2) AS avg_chg_pct,
       SUM(c.close > b.close) AS advances, SUM(c.close < b.close) AS declines
FROM index_master x
JOIN index_membership m ON m.index_id = x.index_id AND m.valid_to IS NULL
JOIN price_daily c ON c.security_id = m.security_id AND c.trade_date = :d
JOIN price_daily b ON b.security_id = m.security_id AND b.trade_date = :b
WHERE x.active = 1 AND x.category = 'SECTORAL'
GROUP BY x.index_id ORDER BY avg_chg_pct DESC;
```

Patterns found on day D:
```sql
SELECT symbol, pattern, direction FROM v_candle_patterns
WHERE timeframe = 'D' AND bar_date = :d AND sec_type = 'EQ' ORDER BY direction, pattern;
```

Scan hits on day D, grouped by priority:
```sql
SELECT priority, scan_name, symbol, industry, chg_pct, vol_ratio, rsi_d, details
FROM v_scan_results WHERE scan_date = :d ORDER BY priority, scan_code, vol_ratio DESC;
```

One stock's chart data:
```sql
SELECT trade_date, open, high, low, close, volume, sma50, sma200, rsi14
FROM v_daily_ind WHERE symbol = :symbol AND trade_date BETWEEN :from AND :to ORDER BY trade_date;
```
"""


def _fmt(v, cut=60):
    if v is None:
        return ""
    if isinstance(v, Decimal):
        v = float(v)
    if isinstance(v, float):
        return f"{v:.4f}".rstrip("0").rstrip(".")
    if isinstance(v, (datetime, date)):
        return v.isoformat(sep=" ") if isinstance(v, datetime) else v.isoformat()
    s = str(v).replace("|", "\\|").replace("\n", " ")
    return s if cut is None or len(s) <= cut else s[:cut - 3] + "..."


def _table(headers, rows, cut=60):
    out = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    out += ["| " + " | ".join(_fmt(c, cut) for c in r) + " |" for r in rows]
    return "\n".join(out)


def write(out_path=None, sample_rows=3):
    out_path = out_path or (settings.BASE_DIR / "dumpdb.md")
    with db.cursor(commit=False) as cur:
        cur.execute("SELECT DATABASE(), VERSION()")
        dbname, version = cur.fetchone()
        cur.execute("""SELECT TABLE_NAME, TABLE_TYPE FROM information_schema.TABLES
                       WHERE TABLE_SCHEMA = DATABASE() ORDER BY TABLE_TYPE, TABLE_NAME""")
        objects = cur.fetchall()
        tables = [t for t, ty in objects if ty == "BASE TABLE"]
        views = [t for t, ty in objects if ty == "VIEW"]
        counts = {}
        for t in tables:
            cur.execute(f"SELECT COUNT(*) FROM `{t}`")
            counts[t] = cur.fetchone()[0]
        cur.execute("SELECT MIN(trade_date), MAX(trade_date), COUNT(DISTINCT trade_date) FROM price_daily")
        dmin, dmax, ndays = cur.fetchone()

        md = [f"# {dbname} database reference",
              f"Generated {datetime.now():%Y-%m-%d %H:%M} by `market dumpdb` from MySQL {version}. "
              f"Re-run it after schema changes.",
              f"\nDaily data: {dmin} to {dmax} ({ndays} trading days).\n",
              "## Contents", _table(["Object", "Type", "Rows", "What it holds"],
                                    [(f"[{t}](#{t})", "table", f"{counts[t]:,}", ABOUT.get(t, "")) for t in tables
                                     if t not in OPERATIONAL]
                                    + [(f"[{v}](#{v})", "view", "", ABOUT.get(v, "")) for v in views]
                                    + [(f"[{t}](#{t})", "table (operational)", f"{counts[t]:,}", ABOUT.get(t, ""))
                                       for t in tables if t in OPERATIONAL], cut=None),
              "\n## Relationships",
              "```\nsecurity 1--* price_daily / price_weekly / price_monthly      (security_id)\n"
              "price_daily 1--1 indicator_daily                              (security_id, trade_date)\n"
              "price_weekly 1--1 indicator_weekly                            (security_id, week_start)\n"
              "price_monthly 1--1 indicator_monthly                          (security_id, month_start)\n"
              "security 1--* candle_pattern                                  (security_id; timeframe + bar_date)\n"
              "index_master 1--* index_membership *--1 security              (index_id, security_id)\n"
              "index_master.security_id --> security (the index's own prices)\n"
              "watchlist 1--* watchlist_item *--1 security                   (watchlist_id, security_id)\n"
              "listing ..> security                                          (by isin, else exchange + symbol)\n"
              "security 1--* corp_action\n```",
              "\n## Value lists"]
        for t, c in VALUES:
            if t not in tables:
                continue
            cur.execute(f"SELECT `{c}`, COUNT(*) FROM `{t}` GROUP BY `{c}` ORDER BY COUNT(*) DESC")
            vals = cur.fetchall()
            shown = ", ".join(f"`{_fmt(v)}` ({n:,})" for v, n in vals[:60])
            md.append(f"- **{t}.{c}**: {shown}{' ...' if len(vals) > 60 else ''}")
        cur.execute("SELECT code, name, category, members_count FROM index_master WHERE active=1 ORDER BY category, code")
        md += ["\n### Indices", _table(["code", "name", "category", "members"], cur.fetchall())]

        md.append("\n## Tables")
        for t in tables:
            md.append(f"\n### {t}\n{ABOUT.get(t, '')}  \nRows: {counts[t]:,}\n")
            cur.execute("""SELECT COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, COLUMN_KEY, COLUMN_DEFAULT, COLUMN_COMMENT
                           FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s
                           ORDER BY ORDINAL_POSITION""", (t,))
            cols = cur.fetchall()
            md.append(_table(["column", "type", "null", "key", "default", "comment"], cols, cut=None))
            cur.execute("""SELECT INDEX_NAME, GROUP_CONCAT(COLUMN_NAME ORDER BY SEQ_IN_INDEX), MAX(NON_UNIQUE)
                           FROM information_schema.STATISTICS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s
                           GROUP BY INDEX_NAME ORDER BY INDEX_NAME='PRIMARY' DESC, INDEX_NAME""", (t,))
            idx = [f"{n} ({c}){'' if nu else ' unique'}" for n, c, nu in cur.fetchall()]
            if idx:
                md.append("\nKeys: " + "; ".join(idx))
            cur.execute("""SELECT COLUMN_NAME, REFERENCED_TABLE_NAME, REFERENCED_COLUMN_NAME
                           FROM information_schema.KEY_COLUMN_USAGE
                           WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s AND REFERENCED_TABLE_NAME IS NOT NULL""", (t,))
            fks = [f"{c} -> {rt}.{rc}" for c, rt, rc in cur.fetchall()]
            if fks:
                md.append("  \nReferences: " + "; ".join(fks))
            if counts[t]:
                cur.execute("""SELECT GROUP_CONCAT(COLUMN_NAME ORDER BY SEQ_IN_INDEX) FROM information_schema.STATISTICS
                               WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s AND INDEX_NAME='PRIMARY'""", (t,))
                pk = cur.fetchone()[0]
                order = f" ORDER BY {', '.join(f'`{c}` DESC' for c in pk.split(','))}" if pk else ""
                cur.execute(f"SELECT * FROM `{t}`{order} LIMIT {int(sample_rows)}")
                names = [d[0] for d in cur.description]
                md += ["\nSample (latest rows):", _table(names, cur.fetchall())]

        md.append("\n## Views")
        for v in views:
            md.append(f"\n### {v}\n{ABOUT.get(v, '')}\n")
            cur.execute("""SELECT COLUMN_NAME, COLUMN_TYPE FROM information_schema.COLUMNS
                           WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s ORDER BY ORDINAL_POSITION""", (v,))
            md.append("Columns: " + ", ".join(f"`{c}` {ty}" for c, ty in cur.fetchall()))
            where = ""
            if v in ("v_daily_ind",):
                where = f" WHERE trade_date = '{dmax}'" if dmax else ""
            elif v == "v_candle_patterns" and dmax:
                where = f" WHERE timeframe = 'D' AND bar_date = '{dmax}'"
            cur.execute(f"SELECT * FROM `{v}`{where} LIMIT {int(sample_rows)}")
            names = [d[0] for d in cur.description]
            rows = cur.fetchall()
            if rows:
                md += ["\nSample:", _table(names, rows)]
        md.append(GUIDE)

    text = "\n".join(md) + "\n"
    out_path.write_text(text, encoding="utf-8")
    log.info("wrote %s (%d tables, %d views, %.0f KB)", out_path, len(tables), len(views), len(text) / 1024)
    return out_path
