"""Master list of every listed stock: NSE main board, NSE SME (Emerge) and BSE.

Used by the dashboard search (find any stock, not only index members) and by IPO watchlists
(NSE gives each stock's listing date).

Sources, each cached in data/master/ (a copy you save there by hand is used too):
  NSE main board  EQUITY_L.csv       symbol, name, series, listing date, ISIN
  NSE SME         SME_EQUITY_L.csv   same columns
  BSE             bse_scrips.csv     from the BSE scrip list (scrip code, scrip id, ISIN, industry);
                                     if bseindia.com refuses, the provider's BSE instrument list is used
                                     instead (no ISIN, so NSE twins are found by symbol / name)

One company = one stock: a BSE row whose ISIN (or symbol / name) is also on NSE is marked on_nse=1
and is never offered in search - the NSE listing is used.
"""
import io
import json
import logging
import re
from datetime import date, datetime

import pandas as pd

import settings
from db import conn as db

log = logging.getLogger("master")

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

SOURCES = [
    {"exchange": "NSE", "board": "MAIN", "file": "EQUITY_L.csv", "referer": "https://www.nseindia.com/",
     "urls": ["https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv",
              "https://archives.nseindia.com/content/equities/EQUITY_L.csv"]},
    {"exchange": "NSE", "board": "SME", "file": "SME_EQUITY_L.csv", "referer": "https://www.nseindia.com/",
     "urls": ["https://nsearchives.nseindia.com/emerge/corporates/content/SME_EQUITY_L.csv",
              "https://archives.nseindia.com/emerge/corporates/content/SME_EQUITY_L.csv"]},
    {"exchange": "BSE", "board": "MAIN", "file": "bse_scrips.csv", "referer": "https://www.bseindia.com/",
     "urls": ["https://api.bseindia.com/BseIndiaAPI/api/ListofScripData/w?Group=&Scripcode=&industry="
              "&segment=Equity&status=Active"]},
]

COLS = ["symbol", "name", "series", "isin", "listing_date", "face_value", "scrip_code", "industry"]


def _key(c):
    return re.sub(r"[^a-z0-9]", "", str(c).lower())


def _norm_name(s):
    s = str(s or "").upper().replace("&", "AND")
    s = re.sub(r"\b(LIMITED|LTD|THE|CO|COMPANY|CORPORATION|CORP|INDIA|INDUSTRIES|IND)\b", "", s)
    return re.sub(r"[^A-Z0-9]", "", s)


ALIASES = {  # normalised column name -> our column
    "symbol": "symbol", "scripid": "symbol", "tradingsymbol": "symbol",
    "nameofcompany": "name", "scripname": "name", "issuername": "name", "name": "name", "companyname": "name",
    "series": "series", "group": "series",
    "isinnumber": "isin", "isin": "isin", "isincode": "isin",
    "dateoflisting": "listing_date", "listingdate": "listing_date",
    "facevalue": "face_value",
    "scripcd": "scrip_code", "scripcode": "scrip_code", "securitycode": "scrip_code", "exchangetoken": "scrip_code",
    "industry": "industry",
    "status": "status",
}


def parse(text, kind="csv"):
    """Exchange file (CSV or BSE JSON) -> DataFrame with COLS."""
    if kind == "json":
        data = json.loads(text)
        if isinstance(data, dict):
            data = data.get("Table") or data.get("data") or []
        df = pd.DataFrame(data)
    else:
        df = pd.read_csv(io.StringIO(text), dtype=str)
    out = {}
    for c in df.columns:
        k = ALIASES.get(_key(c))
        if k and k not in out:          # first matching column wins (scrip_name before issuer_name)
            out[k] = df[c]
    df = pd.DataFrame(out)
    if "symbol" not in df.columns:
        raise ValueError("not an exchange list (no symbol / scrip id column)")
    if "status" in df.columns:
        df = df[df["status"].fillna("Active").astype(str).str.strip().str.lower().isin(["active", ""])]
    for c in COLS:
        if c not in df.columns:
            df[c] = None
    df = df[COLS].copy()
    for c in ("symbol", "name", "series", "isin", "scrip_code", "industry"):
        df[c] = df[c].astype("string").str.strip().replace({"": pd.NA, "-": pd.NA, "nan": pd.NA})
    df["symbol"] = df["symbol"].str.upper()
    df = df[df["symbol"].notna()]
    raw = df["listing_date"].astype("string").str.strip()
    ld = pd.to_datetime(raw, format="%d-%b-%Y", errors="coerce")
    miss = ld.isna() & raw.notna()
    if miss.any():
        ld[miss] = pd.to_datetime(raw[miss], dayfirst=True, errors="coerce", format="mixed")
    df["listing_date"] = ld.dt.date
    df["face_value"] = pd.to_numeric(df["face_value"], errors="coerce")
    df.loc[~df["isin"].fillna("").str.fullmatch(r"[A-Z0-9]{12}"), "isin"] = pd.NA
    return df.drop_duplicates("symbol").reset_index(drop=True)


_session = None


def _download(url, referer):
    import requests
    global _session
    if _session is None:
        _session = requests.Session()
        _session.headers.update({"User-Agent": UA, "Accept": "*/*", "Accept-Language": "en-US,en;q=0.9"})
    r = _session.get(url, timeout=40, headers={"Referer": referer, "Origin": referer.rstrip("/")})
    if r.status_code in (401, 403, 429):
        raise RuntimeError(f"refused ({r.status_code}) - a VPN or too many requests can cause this")
    r.raise_for_status()
    return r.text


def _age_days(path):
    return (date.today() - datetime.fromtimestamp(path.stat().st_mtime).date()).days if path.exists() else None


def fetch(src, force=False):
    """Return (DataFrame, how) for one source: recent cache -> download -> older/hand-saved file."""
    path = settings.MASTER_DIR / src["file"]
    age = _age_days(path)
    if not force and age is not None and age < settings.MASTER_REFRESH_DAYS:
        return parse(path.read_text(encoding="utf-8-sig")), "cache"
    errors = []
    if not settings.OFFLINE:
        for url in src["urls"]:
            try:
                text = _download(url, src["referer"])
                df = parse(text, "json" if "BseIndiaAPI" in url else "csv")
                if len(df) < 50:
                    raise ValueError(f"only {len(df)} rows")
                df.to_csv(path, index=False)
                return df, "download"
            except Exception as e:
                errors.append(f"{url.split('/')[2]}: {e}")
    if path.exists():
        if errors:
            log.warning("%s %s: download failed (%s) - using saved copy from %s", src["exchange"], src["board"],
                        "; ".join(errors), datetime.fromtimestamp(path.stat().st_mtime).date())
        return parse(path.read_text(encoding="utf-8-sig")), "cache" if not errors else "saved"
    raise RuntimeError("; ".join(errors) or f"OFFLINE=1 and no {path.name} in {settings.MASTER_DIR}")


def _bse_from_provider(provider):
    if provider is None:
        return None
    try:
        df = provider.list_exchange_equities("BSE")
    except Exception as e:
        log.warning("BSE list from %s failed: %s", getattr(provider, "code", "provider"), e)
        return None
    if df is None or not len(df):
        return None
    for c in COLS:
        if c not in df.columns:
            df[c] = None
    df = df[COLS].copy()
    df["symbol"] = df["symbol"].astype(str).str.upper().str.strip()
    return df.drop_duplicates("symbol")


def refresh(provider=None, force=False):
    """Load all sources into `listing`, then recalculate IPO watchlists. Returns {(exchange, board): rows}."""
    today = date.today()
    got, frames = {}, {}
    for src in SOURCES:
        tag = (src["exchange"], src["board"])
        try:
            df, how = fetch(src, force)
        except Exception as e:
            df, how = None, None
            if src["exchange"] == "BSE":
                df = _bse_from_provider(provider)
                how = "provider" if df is not None else None
            if df is None:
                log.warning("%s %-4s list not available: %s", src["exchange"], src["board"], e)
                continue
        frames[tag] = (df, how)

    nse = pd.concat([f[0] for t, f in frames.items() if t[0] == "NSE"], ignore_index=True) if any(
        t[0] == "NSE" for t in frames) else pd.DataFrame(columns=COLS)
    nse_isin = set(nse["isin"].dropna())
    nse_sym = set(nse["symbol"].dropna())
    nse_names = set(nse["name"].dropna().map(_norm_name)) - {""}
    if not len(nse):     # no NSE list at all: fall back to what is already stored
        stored = db.query_df("SELECT symbol, isin, name FROM listing WHERE exchange='NSE'")
        nse_isin, nse_sym = set(stored.isin.dropna()), set(stored.symbol)
        nse_names = set(stored.name.dropna().map(_norm_name)) - {""}

    with db.cursor() as cur:
        for (exch, board), (df, how) in frames.items():
            if exch == "BSE":
                twin = df["isin"].isin(nse_isin) | (df["isin"].isna() & (
                    df["symbol"].isin(nse_sym) | df["name"].map(_norm_name).isin(nse_names)))
                on_nse = twin.astype(int)
            else:
                on_nse = pd.Series(1, index=df.index)
            rows = [(exch, r.symbol, board, _v(r.isin), _v(r.name, 200), _v(r.series, 5), _v(r.scrip_code, 12),
                     _v(r.listing_date), _v(r.face_value), _v(r.industry, 100), int(o), how, today)
                    for r, o in zip(df.itertuples(index=False), on_nse)]
            db.upsert(cur, "listing", ["exchange", "symbol", "board", "isin", "name", "series", "scrip_code",
                                       "listing_date", "face_value", "industry", "on_nse", "source", "last_seen"],
                      rows, update_cols=(["scrip_code", "on_nse", "source", "last_seen"] if how == "provider" else
                                         ["board", "isin", "name", "series", "scrip_code", "listing_date",
                                          "face_value", "industry", "on_nse", "source", "last_seen"]))
            extra = f", {int((on_nse == 0).sum())} only on BSE" if exch == "BSE" else ""
            got[(exch, board)] = len(rows)
            log.info("%s %-4s %5d stocks via %s%s", exch, board, len(rows), how, extra)
    from agents import watchlists
    watchlists.refresh_rules()
    return got


def _v(v, cut=None):
    if v is None or (not isinstance(v, str) and pd.isna(v)):
        return None
    if isinstance(v, str) and cut:
        return v[:cut]
    return v.item() if hasattr(v, "item") else v


def current_cutoff(cur, exchange, board):
    """Rows seen on or after this date are still listed (allows a few days of failed downloads)."""
    cur.execute("SELECT MAX(last_seen) FROM listing WHERE exchange=%s AND board=%s", (exchange, board))
    newest = cur.fetchone()[0]
    return None if newest is None else newest - pd.Timedelta(days=5).to_pytimedelta()
