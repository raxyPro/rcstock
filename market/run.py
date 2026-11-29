"""rcstock market data system - command line.

Zerodha login is done in rcstock\\libs (login.bat zerodha-rax) before the download commands.

    market init-db              create tables/views in the rcstock database
    market universe             load index members from niftyindices.com (re-downloads weekly; --force = now)
    market master               load the list of every NSE / NSE SME / BSE stock (search + IPO watchlists)
    market watch                watchlists: list | show CODE | new CODE "Name" | add CODE TCS,INFY | remove CODE TCS
                                | drop CODE | ipo --years 3 [--sme] | load   (stocks in watchlists join the universe)
    market map                  match securities to the provider's instrument ids
    market backfill             load HISTORY_YEARS of daily data for securities not loaded yet
    market daily                daily delta + split/bonus check (backfills anything new)
    market daily --full         weekly safety net: re-download full history for all
    market bars                 bars + SMA + RSI(14) + candlestick patterns: daily, weekly, monthly
    market bars --tf weekly     only one timeframe (daily | weekly | monthly);  --full rewrites everything
    market all                  universe -> master -> map -> daily -> bars -> scans   (the normal daily run)
    market fetch                download only: universe -> master -> map -> daily   (process elsewhere / later)
    market status               health report
    market scans                run the deal scanners for the latest day and store the results
    market scans --date 2026-09-10 | --from 2026-09-01 --to 2026-10-16 | --only 1,3
    market dumpdb               write dumpdb.md: all tables, columns, sample rows, query guide
    market web                  start the PHP dashboard at http://localhost:8085
    market trades               sync trades from ICICI Direct / Dhan / Zerodha into tradeall (last 7 days)
    market trades --broker dhan --segment fno --from 2026-10-01 --to 2026-10-22
    market trades dhan fno 2026-10-01 2026-10-22        (same, positional)
    market trades zerodha --file tradebook.csv          Zerodha history from the Console tradebook CSV

Options: --symbols TCS,INFY   --limit 20   --provider fake   --tf daily,weekly
"""
import argparse
import logging
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import settings                       # noqa: E402
from providers.base import AuthError, get_provider   # noqa: E402


def setup_logging():
    fmt = logging.Formatter("%(asctime)s %(levelname)-7s %(name)-8s %(message)s", "%H:%M:%S")
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    fh = logging.FileHandler(settings.LOG_DIR / f"market_{date.today():%Y%m%d}.log", encoding="utf-8")
    fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(name)-8s %(message)s"))
    root.addHandler(sh)
    root.addHandler(fh)
    logging.getLogger("mysql.connector").setLevel(logging.WARNING)


def run_web(port, log):
    import shutil
    import subprocess
    import webbrowser
    php = shutil.which("php")
    if not php:
        log.error("php not found on PATH - install PHP 8 or add its folder to PATH")
        return 4
    web = settings.BASE_DIR / "web"
    url = f"http://localhost:{port}/"
    log.info("dashboard at %s  (Ctrl+C to stop)", url)
    try:
        webbrowser.open(url)
    except Exception:
        pass
    try:
        return subprocess.call([php, "-S", f"localhost:{port}", "-t", str(web)])
    except KeyboardInterrupt:
        return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="market", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["init-db", "universe", "map", "backfill", "daily",
                                        "bars", "weekly", "monthly", "all", "fetch", "status", "dumpdb", "web", "scans",
                                        "master", "watch", "trades"])
    ap.add_argument("args", nargs="*", help="watch: action and its arguments; trades: BROKER SEGMENT FROM TO")
    ap.add_argument("--full", action="store_true", help="daily: re-download all history; bars: rewrite all rows")
    ap.add_argument("--tf", help="bars: daily,weekly,monthly (default all three)")
    ap.add_argument("--symbols", help="comma separated symbols to limit the run")
    ap.add_argument("--limit", type=int, help="only the first N securities (testing)")
    ap.add_argument("--index", help="universe: only these index codes, comma separated")
    ap.add_argument("--force", action="store_true", help="universe / master: download now even if the saved copy is recent")
    ap.add_argument("--years", type=int, help="watch ipo: listed within this many years (default 3)")
    ap.add_argument("--sme", action="store_true", help="watch ipo: include NSE SME (Emerge) listings")
    ap.add_argument("--code", help="watch ipo: list code (default IPO<years>Y)")
    ap.add_argument("--provider", default=settings.PROVIDER)
    ap.add_argument("--date", help="scans: evaluate as of this day (YYYY-MM-DD, default latest)")
    ap.add_argument("--from", dest="date_from", help="scans / trades: first day of a range")
    ap.add_argument("--to", dest="date_to", help="scans / trades: last day of a range")
    ap.add_argument("--broker", help="trades: icicidirect | dhan | zerodha | all (default all)")
    ap.add_argument("--segment", help="trades: equity | fno | currency | commodity | all (default all)")
    ap.add_argument("--file", help="trades: Zerodha Console tradebook CSV to import")
    ap.add_argument("--only", help="scans: priorities to run, e.g. 1,3")
    ap.add_argument("--out", help="dumpdb: output file (default market/dumpdb.md)")
    ap.add_argument("--rows", type=int, default=3, help="dumpdb: sample rows per table")
    ap.add_argument("--port", type=int, default=8085, help="web: port for the PHP dashboard")
    a = ap.parse_args(argv)
    if a.args and a.command not in ("watch", "trades"):
        ap.error(f"unexpected arguments: {' '.join(a.args)}")
    setup_logging()
    log = logging.getLogger("market")
    symbols = a.symbols.split(",") if a.symbols else None

    try:
        if a.command == "init-db":
            from db import conn
            try:
                n = conn.init_schema()
            except RuntimeError as e:
                log.error("%s", e)
                return 3
            log.info("schema ready in database '%s' (%d statements)", settings.DB["database"], n)
            return 0

        if a.command == "dumpdb":
            from agents import dumpdb
            dumpdb.write(Path(a.out) if a.out else None, a.rows)
            return 0
        if a.command == "web":
            return run_web(a.port, log)
        if a.command == "trades":
            from agents import trades
            try:
                return trades.cli(a.args, broker=a.broker, segment=a.segment, date_from=a.date_from,
                                  date_to=a.date_to, file=a.file)
            except ValueError as e:
                log.error("%s", e)
                return 1

        if a.command == "watch" and (a.args[:1] or ["list"])[0].lower() != "load":
            from agents import watchlists
            try:
                watchlists.cli(a.args, years=a.years, sme=a.sme, code=a.code)
            except (LookupError, ValueError) as e:
                log.error("%s", e)
                return 1
            return 0

        provider = get_provider(a.provider)
        if a.command == "status":
            from agents import status
            status.report(provider.code)
            return 0

        steps = {"all": ["universe", "master", "map", "daily", "bars", "scans"],
                 "fetch": ["universe", "master", "map", "daily"],
                 "watch": ["map", "backfill", "bars"]}.get(a.command, [a.command])   # watch load: new stocks only
        master_failed = False
        for step in steps:
            if step == "universe":
                from agents.universe_sync import sync_universe
                ok, fail = sync_universe(a.index.split(",") if a.index else None, force=a.force)
                log.info("universe: %d indices loaded, %d failed", ok, fail)
            elif step == "master":
                from agents import listings
                try:
                    listings.refresh(provider, force=a.force)
                    from agents import fno
                    fno.refresh(provider)
                except AuthError:
                    raise
                except Exception as e:          # never stop the daily run for the stock list
                    log.warning("master list not refreshed: %s", e)
                    master_failed = True
                try:                            # price-only indices (Kite index list), independent of the stock lists
                    from agents import index_extra
                    index_extra.refresh(provider)
                except AuthError:
                    raise
                except Exception as e:
                    log.warning("index list not refreshed: %s", e)
                if master_failed and a.command == "master":   # only fatal when run on its own
                    return 1
            elif step == "map":
                from agents.mapping import sync_mapping
                provider.connect()
                sync_mapping(provider)
            elif step in ("backfill", "daily"):
                from agents import prices
                mode = "full" if a.full else step
                prices.run(provider, mode="backfill" if step == "backfill" else mode, symbols=symbols,
                           limit=a.limit, missing_only=(step == "backfill" and not a.full))
            elif step == "scans":
                from agents import scans
                scans.run(day=a.date, start=a.date_from, end=a.date_to,
                          only=[int(x) for x in a.only.split(",")] if a.only else None)
            elif step in ("bars", "weekly", "monthly"):
                from agents import bars
                tfs = a.tf.split(",") if a.tf else (["weekly"] if step == "weekly" else ["monthly"] if step == "monthly"
                                                     else ["daily", "weekly", "monthly"])
                bars.build(timeframes=tfs, full=a.full)
        return 0
    except AuthError as e:
        log.error("%s", e)
        return 2


if __name__ == "__main__":
    sys.exit(main())
