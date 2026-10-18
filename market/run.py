"""rcstock market data system - command line.

    market init-db              create tables/views in the rcstock database
    market login                daily Zerodha login (access token expires every morning)
    market universe             load Nifty 500 + sectoral index members from niftyindices.com
    market map                  match securities to the provider's instrument ids
    market backfill             load HISTORY_YEARS of daily data for securities not loaded yet
    market daily                daily delta + split/bonus check (backfills anything new)
    market daily --full         weekly safety net: re-download full history for all
    market bars                 bars + SMA + RSI(14) + candlestick patterns: daily, weekly, monthly
    market bars --tf weekly     only one timeframe (daily | weekly | monthly);  --full rewrites everything
    market all                  universe -> map -> daily -> bars   (the normal daily run)
    market status               health report
    market dumpdb               write dumpdb.md: all tables, columns, sample rows, query guide
    market web                  start the PHP dashboard at http://localhost:8085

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
    ap.add_argument("command", choices=["init-db", "login", "universe", "map", "backfill", "daily",
                                        "bars", "weekly", "monthly", "all", "status", "dumpdb", "web"])
    ap.add_argument("--full", action="store_true", help="daily: re-download all history; bars: rewrite all rows")
    ap.add_argument("--tf", help="bars: daily,weekly,monthly (default all three)")
    ap.add_argument("--symbols", help="comma separated symbols to limit the run")
    ap.add_argument("--limit", type=int, help="only the first N securities (testing)")
    ap.add_argument("--index", help="universe: only these index codes, comma separated")
    ap.add_argument("--provider", default=settings.PROVIDER)
    ap.add_argument("--out", help="dumpdb: output file (default market/dumpdb.md)")
    ap.add_argument("--rows", type=int, default=3, help="dumpdb: sample rows per table")
    ap.add_argument("--port", type=int, default=8085, help="web: port for the PHP dashboard")
    a = ap.parse_args(argv)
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

        provider = get_provider(a.provider)
        if a.command == "login":
            provider.login()
            return 0
        if a.command == "status":
            from agents import status
            status.report(provider.code)
            return 0

        steps = ["universe", "map", "daily", "bars"] if a.command == "all" else [a.command]
        for step in steps:
            if step == "universe":
                from agents.universe_sync import sync_universe
                ok, fail = sync_universe(a.index.split(",") if a.index else None)
                log.info("universe: %d indices loaded, %d failed", ok, fail)
            elif step == "map":
                from agents.mapping import sync_mapping
                provider.connect()
                sync_mapping(provider)
            elif step in ("backfill", "daily"):
                from agents import prices
                mode = "full" if a.full else step
                prices.run(provider, mode="backfill" if step == "backfill" else mode, symbols=symbols,
                           limit=a.limit, missing_only=(step == "backfill" and not a.full))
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
