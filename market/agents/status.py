"""Health report: what is loaded, what is missing, recent jobs and detected corporate actions."""
from db import conn as db


def report(provider_code):
    pid = db.scalar("SELECT provider_id FROM provider WHERE code=%s", (provider_code,))
    q = lambda s, p=None: db.query_df(s, p)
    print("\n== Indices ==")
    print(q("""SELECT code, category, members_count AS members, refresh_source AS source,
                      DATE(last_refreshed) AS refreshed
               FROM index_master WHERE active=1 ORDER BY category, code""").to_string(index=False))
    u = q("SELECT sec_type, exchange, COUNT(*) n FROM v_universe GROUP BY sec_type, exchange")
    print("\n== Universe ==\n" + u.to_string(index=False))
    if db.scalar("SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='watchlist'"):
        from agents import watchlists
        w = watchlists.summary()
        print("\n== Watchlists ==\n" + (w.to_string(index=False) if len(w) else "none - e.g.  market watch ipo --years 3"))
        m = q("""SELECT exchange, board, COUNT(*) stocks, CAST(SUM(on_nse = 0) AS SIGNED) bse_only, MAX(last_seen) refreshed,
                        MAX(source) source FROM listing GROUP BY exchange, board""")
        print("\n== Stock list (search / IPO lists) ==\n" + (m.to_string(index=False) if len(m) else "not loaded - run: market master"))
        if db.scalar("SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='fno_stock'"):
            f = q("""SELECT COUNT(*) n, MAX(last_seen) refreshed, MAX(source) source FROM fno_stock
                     WHERE last_seen >= (SELECT MAX(last_seen) FROM fno_stock) - INTERVAL 5 DAY""")
            print("F&O stocks: " + (f"{int(f.n[0])} (refreshed {f.refreshed[0]}, via {f.source[0]})" if int(f.n[0]) else "not loaded - run: market master"))
    if pid is None:
        print(f"\nprovider '{provider_code}' not used yet - run: market map")
        return
    print("\n== Not mapped to provider ==")
    nm = q("""SELECT u.sec_type, u.symbol FROM v_universe u
              LEFT JOIN security_map m ON m.security_id=u.security_id AND m.provider_id=%s
              WHERE m.security_id IS NULL ORDER BY 1,2""", (pid,))
    import pandas as pd, settings
    cfg = pd.read_csv(settings.INDICES_FILE, dtype=str).fillna("")
    col = f"{provider_code}_symbol"
    skip = set(cfg.loc[cfg[col] == "-", "name"].str.upper()) if col in cfg.columns else set()
    if skip:
        nm = nm[~((nm.sec_type == "INDEX") & nm.symbol.str.upper().isin(skip))]
        print(f"({len(skip)} indices have no price at {provider_code} - members still loaded)")
    print(nm.to_string(index=False) if len(nm) else "none")
    print("\n== Price sync ==")
    print(q("""SELECT COALESCE(st.status,'NOT LOADED') status, COUNT(*) n, MIN(st.first_date) first,
                      MAX(st.last_date) last, SUM(st.row_count) rows_
               FROM v_universe u JOIN security_map m ON m.security_id=u.security_id AND m.provider_id=%s
               LEFT JOIN sync_state st ON st.security_id=u.security_id AND st.provider_id=%s
               GROUP BY 1""", (pid, pid)).to_string(index=False))
    err = q("""SELECT s.symbol, st.message FROM sync_state st JOIN security s USING(security_id)
               WHERE st.status IN ('ERROR','NO_DATA') LIMIT 15""")
    if len(err):
        print("\n== Errors ==\n" + err.to_string(index=False))
    print("\n== Bars / indicators / patterns ==")
    print(q("""SELECT 'daily' tf, COUNT(*) rows_, MAX(trade_date) latest, SUM(rsi14 IS NOT NULL) with_rsi FROM indicator_daily
               UNION ALL SELECT 'weekly', COUNT(*), MAX(week_start), SUM(rsi14 IS NOT NULL) FROM indicator_weekly
               UNION ALL SELECT 'monthly', COUNT(*), MAX(month_start), SUM(rsi14 IS NOT NULL) FROM indicator_monthly""")
          .to_string(index=False))
    pl = q("""SELECT c.timeframe tf, c.bar_date, c.direction, COUNT(*) n FROM candle_pattern c
              JOIN (SELECT timeframe, MAX(bar_date) d FROM candle_pattern GROUP BY timeframe) m
                ON m.timeframe = c.timeframe AND m.d = c.bar_date
              GROUP BY 1, 2, 3 ORDER BY 1, 3""")
    print("patterns on latest bar:\n" + (pl.to_string(index=False) if len(pl) else "none yet - run: market bars"))
    ca = q("""SELECT c.detected_on, s.symbol, c.ca_type, c.factor, c.first_changed_date
              FROM corp_action c JOIN security s USING(security_id) ORDER BY c.id DESC LIMIT 10""")
    print("\n== Recent corporate actions detected ==\n" + (ca.to_string(index=False) if len(ca) else "none"))
    print("\n== Last jobs ==")
    print(q("""SELECT job, started_at, TIMESTAMPDIFF(SECOND, started_at, finished_at) secs, status,
                      items_ok ok, items_fail fail FROM job_log ORDER BY id DESC LIMIT 8""").to_string(index=False))
