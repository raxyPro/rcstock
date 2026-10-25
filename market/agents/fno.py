"""Stocks with futures & options on NSE (table fno_stock), refreshed by  market master.

Source: the provider's F&O contract list (Kite NFO instruments: every stock future and its lot size).
If that isn't available (not logged in, other provider) NSE's lot-size file fo_mktlots.csv is used -
downloaded to data\\master\\ or saved there by hand.
Index underlyings (NIFTY, BANKNIFTY ...) are left out: only stocks.
"""
import csv
import io
import logging
from datetime import date

import pandas as pd

import settings
from db import conn as db

log = logging.getLogger("fno")

NSE_LOTS = ["https://nsearchives.nseindia.com/content/fo/fo_mktlots.csv",
            "https://archives.nseindia.com/content/fo/fo_mktlots.csv"]
INDEX_UNDERLYINGS = {"NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY", "NIFTYNXT50", "SENSEX", "BANKEX", "SENSEX50"}


def parse_nse_lots(text):
    """fo_mktlots.csv: UNDERLYING, SYMBOL, then one lot-size column per expiry month (padded with spaces)."""
    rows = []
    for r in csv.reader(io.StringIO(text)):
        r = [c.strip() for c in r]
        if len(r) < 3 or not r[1] or r[1].upper() == "SYMBOL":
            continue
        lot = next((int(float(c)) for c in r[2:] if c.replace(".", "", 1).isdigit()), None)
        if lot:
            rows.append((r[1].upper(), lot))
    return pd.DataFrame(rows, columns=["symbol", "lot_size"])


def _from_nse():
    path = settings.MASTER_DIR / "fo_mktlots.csv"
    if not settings.OFFLINE:
        from agents.listings import _download
        for url in NSE_LOTS:
            try:
                text = _download(url, "https://www.nseindia.com/")
                df = parse_nse_lots(text)
                if len(df) > 20:
                    path.write_text(text, encoding="utf-8")
                    return df, "nse"
            except Exception as e:
                log.info("NSE lot file %s: %s", url.split("/")[2], e)
    if path.exists():
        return parse_nse_lots(path.read_text(encoding="utf-8-sig")), "nse-saved"
    return None, None


def refresh(provider=None):
    df, src = None, None
    if provider is not None:
        try:
            df = provider.list_fno()
            src = getattr(provider, "code", "provider")
        except Exception as e:
            log.warning("F&O list from %s failed (%s) - trying NSE's lot file", getattr(provider, "code", "provider"), e)
            df = None
    if df is None or not len(df):
        df, src = _from_nse()
    if df is None or not len(df):
        log.warning("F&O stock list not refreshed: no provider list and no fo_mktlots.csv in %s", settings.MASTER_DIR)
        return 0
    df = df.dropna(subset=["symbol"]).copy()
    df["symbol"] = df["symbol"].astype(str).str.strip().str.upper()
    df = df[~df["symbol"].isin(INDEX_UNDERLYINGS)].drop_duplicates("symbol")
    today = date.today()
    rows = [(r.symbol, None if pd.isna(r.lot_size) else int(r.lot_size), src, today) for r in df.itertuples(index=False)]
    with db.cursor() as cur:
        db.upsert(cur, "fno_stock", ["symbol", "lot_size", "source", "last_seen"], rows,
                  update_cols=["lot_size", "source", "last_seen"])
        cur.execute("SELECT COUNT(*) FROM fno_stock WHERE last_seen < %s", (today,))
        gone = cur.fetchone()[0]
    log.info("F&O stocks: %d via %s%s", len(rows), src, f" ({gone} no longer in F&O)" if gone else "")
    return len(rows)
