"""Compare price data from the four rcstock data sources for one NSE stock.

    python compare_sources.py RELIANCE
    python compare_sources.py RELIANCE --days 30           (shorter window; default 3 months)
    python compare_sources.py RELIANCE --depth             history depth: daily candles from 1 Jan 1980

Sources (libraries in rcstock\\libs, profiles from libs\\broker.config):
    ic  ICICI Breeze   (profile ic-rax)        - log in first:  libs\\login.bat ic-rax
    zd  Zerodha Kite   (profile zerodha-rax)   - log in first:  libs\\login.bat zerodha-rax
    dh  Dhan           (profile dhan-rax)      - token must be valid:  libs\\login.bat dhan-rax
    yh  Yahoo Finance  (no login)

Downloads the last 3 months of DAILY and 1-MINUTE candles from every source and compares them candle by candle
(open, high, low, close, volume). Two values match when they differ by at most 0.05%.
Yahoo keeps only about the last 30 days of 1-minute data, so Yahoo joins the 1-minute comparison only for
those days. A source that fails (no login, no data) is reported and the others are still compared.

Output: Agent\\output\\compare_sources\\<SYMBOL>_<date>_<time>.xlsx with sheets
    Summary      per source: candles, first/last, error; per pair and field: common candles, % matching, max diff
    Daily        all sources side by side, one row per day, with the worst difference per field
    1min         the same for 1-minute candles
    Daily diffs  only the days where open / high / low / close differ by more than the tolerance between sources
    1min diffs   the same for 1-minute candles (first 100,000 rows); volume differences are shown but not listed here
and a short summary in the window.

--depth asks every source for DAILY candles from 1 Jan 1980 to today (in chunks where a source limits the range)
and reports how far back each one really goes: earliest and latest date, number of candles, the biggest gap,
and where the sources overlap the same 0.05% price comparison as above.
Output: Agent\\output\\compare_sources\\<SYMBOL>_depth_<date>_<time>.xlsx (Depth summary, Daily, Daily diffs).
"""
import argparse
import os
import sys
import time
import traceback
from datetime import date, datetime, timedelta
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

TOOLS_DIR = Path(__file__).resolve().parent
RCSTOCK = TOOLS_DIR.parents[1]                                      # rcstock\Agent\tools -> rcstock
LIBS_DIR = Path(os.environ.get("RCSTOCK_LIBS", RCSTOCK / "libs")).resolve()
OUT_DIR = RCSTOCK / "Agent" / "output" / "compare_sources"

TOLERANCE_PCT = 0.05                                                # match = difference <= 0.05%
FIELDS = ["open", "high", "low", "close", "volume"]
SOURCES = {"ic": "ICICI Breeze", "zd": "Zerodha", "yh": "Yahoo", "dh": "Dhan"}
PROFILES = {"ic": "ic-rax", "zd": "zerodha-rax", "dh": "dhan-rax", "yh": "yahoo"}
SESSION = ("09:15", "15:29")                                        # 1-minute candles kept (start times)


# ------------------------------------------------------------------------------------------- helpers
def libs():
    if not (LIBS_DIR / "broker_cfg.py").exists():
        sys.exit(f"rcstock libs not found at {LIBS_DIR} (set RCSTOCK_LIBS to the libs folder)")
    if str(LIBS_DIR) not in sys.path:
        sys.path.insert(0, str(LIBS_DIR))


def chunks(start, end, days):
    """[start, end] in pieces of at most `days` calendar days."""
    s = start
    while s <= end:
        e = min(s + timedelta(days=days - 1), end)
        yield s, e
        s = e + timedelta(days=1)


def normalise(df, tf, dt_col="dt"):
    """-> DataFrame indexed by 'key' (date for daily, minute timestamp for 1-minute) with FIELDS as floats."""
    if df is None or len(df) == 0:
        return pd.DataFrame(columns=FIELDS)
    d = df.copy()
    if dt_col not in d.columns:
        for c in ("datetime", "date", "timestamp", "index"):
            if c in d.columns:
                dt_col = c
                break
    t = pd.to_datetime(d[dt_col], errors="coerce")
    if getattr(t.dt, "tz", None) is not None:
        t = t.dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
    d["key"] = t.dt.normalize() if tf == "D" else t.dt.floor("min")
    d = d.dropna(subset=["key"])
    if tf == "1m":
        hm = d["key"].dt.strftime("%H:%M")
        d = d[(hm >= SESSION[0]) & (hm <= SESSION[1])]
    out = pd.DataFrame({f: pd.to_numeric(d[f], errors="coerce") if f in d.columns else np.nan for f in FIELDS})
    out.index = d["key"].values
    out.index.name = "key"
    out = out[~out.index.duplicated(keep="last")].sort_index()
    return out.dropna(subset=["close"])


# ------------------------------------------------------------------------------------------- fetchers
# each returns the raw frame from the library; normalise() turns it into the common shape

def fetch_zd(sym, start, end, tf):
    from srvZerodha import SrvZerodha
    z = SrvZerodha(PROFILES["zd"])
    if tf == "D":
        return z.history(sym, start, end, interval="day")
    parts = []
    for s, e in chunks(start, end, 55):                              # Kite: 60 days of minute candles per call
        parts.append(z.history(sym, s, e, interval="minute"))
        time.sleep(0.35)                                             # 3 requests / second
    return pd.concat(parts, ignore_index=True) if parts else None


def fetch_dh(sym, start, end, tf):
    from srvDhan import SrvDhan
    d = SrvDhan(PROFILES["dh"])
    if tf == "D":                                                    # Dhan's to_date is exclusive
        return d.history(sym, start, end + timedelta(days=1), interval="day")
    parts = []
    for s, e in chunks(start, end, 30):
        parts.append(d.history(sym, s, e + timedelta(days=1), interval=1))
        time.sleep(0.5)
    return pd.concat(parts, ignore_index=True) if parts else None


_IC_CODE = {}


def breeze_code(b, sym):
    """ICICI stock code for an NSE symbol (RELIANCE -> RELIND) via Breeze get_names."""
    if sym in _IC_CODE:
        return _IC_CODE[sym]
    res = b.call("names", raw=True, exchange_code="NSE", stock_code=sym)
    code = None
    if isinstance(res, dict):
        src = res.get("Success") if isinstance(res.get("Success"), dict) else res
        for k, v in src.items():
            if "isec_stock_code" in str(k).lower() and v:
                code = str(v).strip()
                break
    if not code:
        raise RuntimeError(f"Breeze has no ICICI stock code for NSE:{sym} (get_names returned {res})")
    _IC_CODE[sym] = code
    return code


def fetch_ic(sym, start, end, tf):
    from srvBreeze import SrvBreeze
    b = SrvBreeze(PROFILES["ic"])
    code = breeze_code(b, sym)
    if tf == "D":
        return b.call("historical", interval="1day", from_date=start, to_date=end,
                      stock_code=code, exchange_code="NSE", product_type="cash")
    parts = []
    for s, e in chunks(start, end, 2):                               # Breeze: 1,000 candles per call (~2.6 days)
        df = b.call("historical_v2", interval="1minute", from_date=s, to_date=e,
                    stock_code=code, exchange_code="NSE", product_type="cash")
        if isinstance(df, pd.DataFrame) and len(df):
            parts.append(df)
        time.sleep(0.3)
    return pd.concat(parts, ignore_index=True) if parts else None


def fetch_yh(sym, start, end, tf):
    from srvYahoo import SrvYahoo
    y = SrvYahoo(PROFILES["yh"])
    if tf == "D":
        return y.history(symbol=sym, start=start, end=end, interval="1d", auto_adjust=False)
    first = max(start, date.today() - timedelta(days=29))            # Yahoo keeps ~30 days of 1-minute data
    parts = []
    for s, e in chunks(first, end, 7):                               # and gives at most 8 days per call
        parts.append(y.history(symbol=sym, start=s, end=e, interval="1m", auto_adjust=False))
        time.sleep(0.5)
    return pd.concat(parts, ignore_index=True) if parts else None


FETCH = {"ic": fetch_ic, "zd": fetch_zd, "yh": fetch_yh, "dh": fetch_dh}

# --depth: calendar days per daily request (None = try the whole range in one call, chunks if that fails)
DEPTH_START = date(1980, 1, 1)
DEPTH_CHUNK = {"ic": 1400, "zd": 1990, "dh": None, "yh": None}       # Breeze 1,000 candles, Kite 2,000 days per call
DEPTH_FALLBACK_CHUNK = 3650


def depth_fetch(src, sym, start, end):
    """Daily candles start..end for one source, chunked as the source needs. Returns (frame, failed chunks)."""
    fn, size = FETCH[src], DEPTH_CHUNK[src]
    if size is None:
        try:
            return normalise(fn(sym, start, end, "D"), "D"), 0
        except Exception:
            size = DEPTH_FALLBACK_CHUNK                               # range refused: fall back to chunks
    parts, failed, last_err = [], 0, None
    for s, e in chunks(start, end, size):
        try:
            df = normalise(fn(sym, s, e, "D"), "D")
            if len(df):
                parts.append(df)
        except Exception as ex:                                       # e.g. "no data" before listing
            failed += 1
            last_err = ex
    if not parts and last_err is not None:
        raise last_err
    out = pd.concat(parts) if parts else pd.DataFrame(columns=FIELDS)
    return out[~out.index.duplicated(keep="last")].sort_index(), failed


def biggest_gap(idx):
    if len(idx) < 2:
        return None, None, 0
    d = pd.Series(idx[1:] - idx[:-1], index=idx[1:])
    end = d.idxmax()
    return idx[idx.get_loc(end) - 1], end, int(d.max().days)


def run_depth(sym):
    end = date.today()
    print(f"\nNSE:{sym}  history depth: daily candles from {DEPTH_START} to {end}")
    data, rows = {}, []
    for src, name in SOURCES.items():
        t0 = time.time()
        print(f"  {name:<13} ...", end=" ", flush=True)
        row = {"source": f"{src} ({name})"}
        try:
            df, failed = depth_fetch(src, sym, DEPTH_START, end)
            data[src] = df
            if len(df):
                g0, g1, gd = biggest_gap(df.index)
                yrs = (df.index.max() - df.index.min()).days / 365.25
                row.update(earliest=df.index.min().date(), latest=df.index.max().date(), candles=len(df),
                           years=round(yrs, 1), biggest_gap_days=gd,
                           gap_from=g0.date() if g0 is not None else None, gap_to=g1.date() if g1 is not None else None,
                           failed_requests=failed, error="")
                print(f"{len(df):>6} candles  {df.index.min():%Y-%m-%d} .. {df.index.max():%Y-%m-%d}  "
                      f"({yrs:.1f} years, biggest gap {gd} days)  ({time.time() - t0:.0f}s)")
            else:
                row.update(candles=0, error="no candles returned")
                print("no candles")
        except Exception as e:
            row.update(candles=0, error=f"{type(e).__name__}: {e}")
            print(f"FAILED  {row['error'][:150]}")
            if os.environ.get("COMPARE_DEBUG"):
                traceback.print_exc()
        rows.append(row)
    depth = pd.DataFrame(rows)
    wide, srcs = side_by_side(data, "D")
    pairs = pair_stats(data, srcs, "D")
    if not depth.empty and "earliest" in depth:
        ok = depth.dropna(subset=["earliest"])
        if len(ok):
            best = ok.sort_values("earliest").iloc[0]
            print(f"\n  Deepest history: {best['source']} from {best['earliest']}")
    print_pairs(pairs, "Daily, over the common history")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUT_DIR / f"{sym}_depth_{datetime.now():%Y%m%d_%H%M}.xlsx"
    results = {"D": {"wide": wide, "pairs": pairs, "sources": depth}, "1m": {"wide": pd.DataFrame(),
               "pairs": pd.DataFrame(), "sources": pd.DataFrame()}}
    write_excel(path, sym, DEPTH_START, end, results, title="Depth summary")
    print(f"\nExcel: {path}")
    return 0


def download(sym, start, end, tf):
    """{source: normalised frame}, {source: error text}."""
    data, errors = {}, {}
    for src, fn in FETCH.items():
        t0 = time.time()
        label = "daily" if tf == "D" else "1-minute"
        print(f"  {SOURCES[src]:<13} {label:<9} ...", end=" ", flush=True)
        try:
            df = normalise(fn(sym, start, end, tf), tf)
            data[src] = df
            span = f"{df.index.min():%Y-%m-%d} .. {df.index.max():%Y-%m-%d}" if len(df) else "no candles"
            print(f"{len(df):>6} candles  {span}  ({time.time() - t0:.0f}s)")
            if not len(df):
                errors[src] = "no candles returned"
        except Exception as e:
            msg = f"{type(e).__name__}: {e}"
            errors[src] = msg
            print(f"FAILED  {msg[:150]}")
            if os.environ.get("COMPARE_DEBUG"):
                traceback.print_exc()
    return data, errors


# ------------------------------------------------------------------------------------------- comparison
def pct_diff(a, b):
    a, b = a.astype(float), b.astype(float)
    base = np.where(np.abs(b) > 0, np.abs(b), np.abs(a))
    with np.errstate(divide="ignore", invalid="ignore"):
        d = np.abs(a - b) / base * 100
    return pd.Series(np.where((a == b) | ((a == 0) & (b == 0)), 0.0, d), index=a.index)


def side_by_side(data, tf):
    """One row per candle: <field>_<src> for every source + worst % difference per field."""
    srcs = [s for s in SOURCES if s in data and len(data[s])]
    if not srcs:
        return pd.DataFrame(), srcs
    keys = sorted(set().union(*[data[s].index for s in srcs]))
    wide = pd.DataFrame(index=pd.Index(keys, name="date" if tf == "D" else "time"))
    for f in FIELDS:
        for s in srcs:
            wide[f"{f}_{s}"] = data[s][f].reindex(wide.index)
    wide.insert(0, "sources", wide[[f"close_{s}" for s in srcs]].notna().sum(axis=1))
    for f in FIELDS:
        vals = wide[[f"{f}_{s}" for s in srcs]]
        hi, lo = vals.max(axis=1), vals.min(axis=1)
        with np.errstate(divide="ignore", invalid="ignore"):
            wide[f"{f}_diff%"] = np.where(lo > 0, (hi / lo - 1) * 100, np.where(hi == lo, 0.0, np.nan)).round(3)
    return wide, srcs


def pair_stats(data, srcs, tf):
    rows = []
    for a, b in combinations(srcs, 2):
        A, B = data[a], data[b]
        common = A.index.intersection(B.index)
        row = {"timeframe": "Daily" if tf == "D" else "1-minute", "pair": f"{a} vs {b}",
               "common": len(common), f"only {a}": len(A.index.difference(B.index)),
               f"only {b}": len(B.index.difference(A.index))}
        only_a, only_b = row.pop(f"only {a}"), row.pop(f"only {b}")
        row["only in first"], row["only in second"] = only_a, only_b
        for f in FIELDS:
            if len(common):
                d = pct_diff(A.loc[common, f], B.loc[common, f])
                row[f"{f} match %"] = round(float((d <= TOLERANCE_PCT).mean() * 100), 2)
                row[f"{f} max diff %"] = round(float(d.max()), 3)
                worst = d.idxmax()
                row[f"{f} worst at"] = worst.strftime("%Y-%m-%d" if tf == "D" else "%Y-%m-%d %H:%M")
            else:
                row[f"{f} match %"] = row[f"{f} max diff %"] = row[f"{f} worst at"] = None
        rows.append(row)
    return pd.DataFrame(rows)


def source_stats(data, errors, tf):
    rows = []
    for s, name in SOURCES.items():
        df = data.get(s)
        n = 0 if df is None else len(df)
        rows.append({"timeframe": "Daily" if tf == "D" else "1-minute", "source": f"{s} ({name})", "candles": n,
                     "first": df.index.min() if n else None, "last": df.index.max() if n else None,
                     "days": df.index.normalize().nunique() if n else 0, "error": errors.get(s, "")})
    return pd.DataFrame(rows)


def print_pairs(pairs, label):
    if pairs.empty:
        print(f"  {label}: fewer than two sources - nothing to compare")
        return
    print(f"\n  {label}: % of common candles within {TOLERANCE_PCT}%")
    print(f"    {'pair':<10}{'common':>8}  " + "".join(f"{f:>9}" for f in FIELDS) + "   only1/only2")
    for r in pairs.to_dict("records"):
        vals = "".join(f"{'-' if r[f'{f} match %'] is None else format(r[f'{f} match %'], '.1f'):>9}" for f in FIELDS)
        print(f"    {r['pair']:<10}{r['common']:>8}  {vals}   {r['only in first']}/{r['only in second']}")


def write_excel(path, sym, start, end, results, title="Summary"):
    try:
        import openpyxl  # noqa: F401
        engine = "openpyxl"
    except ImportError:
        engine = "xlsxwriter"
    with pd.ExcelWriter(path, engine=engine) as xw:
        info = pd.DataFrame({"item": ["symbol", "window", "tolerance", "generated", "note"],
                             "value": [f"NSE:{sym}", f"{start} .. {end}", f"{TOLERANCE_PCT}%",
                                       datetime.now().strftime("%Y-%m-%d %H:%M"),
                                       "Yahoo keeps only ~30 days of 1-minute data. Daily prices: Zerodha and Yahoo are "
                                       "split adjusted; a split / bonus inside the window shows as a daily mismatch."]})
        info.to_excel(xw, sheet_name=title, index=False)
        r = len(info) + 2
        for tf in ("D", "1m"):
            res = results[tf]
            if res["sources"].empty:
                continue
            res["sources"].to_excel(xw, sheet_name=title, index=False, startrow=r)
            r += len(res["sources"]) + 2
            if not res["pairs"].empty:
                res["pairs"].to_excel(xw, sheet_name=title, index=False, startrow=r)
                r += len(res["pairs"]) + 2
        for tf, name in (("D", "Daily"), ("1m", "1min")):
            wide = results[tf]["wide"]
            if wide.empty:
                continue
            diff_cols = [f"{f}_diff%" for f in ("open", "high", "low", "close")]     # volume rarely matches exactly
            if tf == "D":
                wide = wide.copy()
                wide.index = pd.Index([k.date() for k in wide.index], name="date")
            wide.to_excel(xw, sheet_name=name)
            bad = wide[(wide["sources"] >= 2) & (wide[diff_cols] > TOLERANCE_PCT).any(axis=1)]
            bad.head(100_000).to_excel(xw, sheet_name=f"{name} diffs")


# ------------------------------------------------------------------------------------------- main
def main(argv=None):
    ap = argparse.ArgumentParser(description="Compare daily and 1-minute candles from ICICI, Zerodha, Yahoo and Dhan")
    ap.add_argument("symbol", help="NSE symbol, e.g. RELIANCE")
    ap.add_argument("--days", type=int, default=91, help="calendar days back (default 91 = about 3 months)")
    ap.add_argument("--depth", action="store_true", help="only the history depth check: daily candles from 1 Jan 1980")
    a = ap.parse_args(argv)
    sym = a.symbol.strip().upper().replace("NSE:", "")
    libs()
    if a.depth:
        return run_depth(sym)

    end = date.today()
    start = end - timedelta(days=a.days)
    print(f"\nNSE:{sym}  {start} .. {end}   tolerance {TOLERANCE_PCT}%")
    results = {}
    for tf, label in (("D", "Daily"), ("1m", "1-minute")):
        print(f"\n{label} candles")
        data, errors = download(sym, start, end, tf)
        wide, srcs = side_by_side(data, tf)
        results[tf] = {"wide": wide, "pairs": pair_stats(data, srcs, tf), "sources": source_stats(data, errors, tf)}

    print("\nSummary")
    print_pairs(results["D"]["pairs"], "Daily")
    print_pairs(results["1m"]["pairs"], "1-minute")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUT_DIR / f"{sym}_{datetime.now():%Y%m%d_%H%M}.xlsx"
    write_excel(path, sym, start, end, results)
    print(f"\nExcel: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
