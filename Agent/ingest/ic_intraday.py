# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------
"""
Intraday candles for the Nifty 50 stocks + key indices from ICICI Breeze -> stockdata.tblcm_min

    runag ic-intraday                        delta for every symbol (first run = full history)
    runag ic-intraday --sym RELIANCE,NIFTY   only these symbols (NSE codes)
    runag ic-intraday --full                 re-download the full history (with --sym: only those)
    runag ic-intraday --max-calls 2000       stop after this many Breeze calls (resume next run)

Needs today's Breeze login:  libs\\login.bat ic-rax

How it works
  - Symbols: the Nifty 50 stocks (from NIFTY50_FILE, kept current by  market universe) + the indices in
    INDICES below.
  - Each row keeps the NSE code (nsecode) and the ICICI code (iccode); src = 'ic'
    (later sources: 'zd' Zerodha, 'dh' Dhan) so the same candle from two brokers can sit side by side.
  - Downloads 1-minute and 5-minute candles; 15, 30, 60 and 240-minute candles are built from the
    5-minute ones, anchored at 09:15 each day (60 = 09:15-10:15 ..., 240 = 09:15-13:15 and 13:15-15:30).
  - Delta: re-fetches from the last stored day (so a part-day from a run during market hours is completed).
  - Split / bonus check before each delta: Breeze daily candles for the last SPLIT_DAYS days; if the close
    moved more than SPLIT_MOVE_PCT % up or down vs the previous day, that symbol's stored candles are
    deleted and its full history downloaded again.
  - Breeze allows about 5,000 calls a day; the first load needs ~60 calls per symbol (~3,400 for the 56
    symbols), so it fits in about one day; if it stops at --max-calls (or Breeze refuses), the next run continues.
"""

# ============================ SETTINGS (change here) ============================
PROFILE = "ic-rax"                     # libs\broker.config profile
NIFTY50_FILE = agent_env.RCSTOCK_DIR / "market" / "data" / "index_csv" / "NIFTY50.csv"   # stock list (symbol column)
SRC = "ic"                             # data source code stored in every row
HISTORY_MONTHS = {1: 3, 5: 6, 15: 6, 30: 6, 60: 6, 240: 6}   # candle minutes -> months of history
BUILT_FROM_5MIN = (15, 30, 60, 240)    # built from 5-minute candles (Breeze has no such interval)
SPLIT_DAYS = 2                         # daily candles checked for a split / bonus
SPLIT_MOVE_PCT = 15.0                  # day-to-day close move (%) that triggers a full re-download
MAX_CALLS = 4800                       # stop before Breeze's ~5,000 calls/day (override with --max-calls)
CALL_GAP_SEC = 0.65                    # pause between calls (Breeze allows ~100 calls/minute)
CHUNK_DAYS = {"1minute": 2, "5minute": 12, "1day": 30}   # calendar days per call (<= 1000 candles)

# NSE code -> (candidate ICICI codes, exchange). The first candidate that returns data is used and cached.
INDICES = {
    "NIFTY":      (["NIFTY"], "NSE"),
    "BANKNIFTY":  (["CNXBAN"], "NSE"),
    "FINNIFTY":   (["NIFFIN", "FINNIFTY"], "NSE"),
    "MIDCPNIFTY": (["NIFSEL", "NIFMID", "MIDCPNIFTY"], "NSE"),
    "NIFTYNXT50": (["NIFJUN", "NIFNXT", "NIFTYJR", "NIFTYNXT50"], "NSE"),
    "SENSEX":     (["BSESEN", "SENSEX"], "BSE"),
}
IC_CODE_OVERRIDES = {}                 # e.g. {"M&M": "MAHMAH"} if Breeze's name lookup gets one wrong
# ================================================================================

import argparse
import csv
import time
from datetime import date, datetime, timedelta

import pandas as pd
import srv_mysql as sdata

TABLE = "tblcm_min"
CODES_FILE = agent_env.AGENT_DIR / "data" / "ic_codes.csv"
DDL = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
  src        CHAR(2)       NOT NULL COMMENT 'ic = ICICI Breeze, zd = Zerodha, dh = Dhan',
  nsecode    VARCHAR(20)   NOT NULL COMMENT 'NSE symbol e.g. RELIANCE, NIFTY',
  iccode     VARCHAR(20)   NULL     COMMENT 'ICICI Breeze stock code e.g. RELIND',
  exch       VARCHAR(4)    NOT NULL DEFAULT 'NSE',
  tf         SMALLINT      NOT NULL COMMENT 'candle size in minutes: 1 5 15 30 60 240',
  ts         DATETIME      NOT NULL COMMENT 'candle start time',
  opn        DECIMAL(12,2) NULL,
  hgh        DECIMAL(12,2) NULL,
  low        DECIMAL(12,2) NULL,
  cls        DECIMAL(12,2) NOT NULL,
  vol        BIGINT        NULL,
  updated_at TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (src, nsecode, tf, ts),
  KEY ix_tf_ts (tf, ts)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
"""


class StopRun(Exception):
    """Call budget used up or Breeze refused more calls - stop cleanly, next run continues."""


class Breeze:
    """Thin wrapper over libs/srvBreeze with call counting and pacing."""

    def __init__(self, max_calls):
        from srvBreeze import SrvBreeze
        self.b = SrvBreeze(PROFILE)
        self.max_calls, self.calls, self._last = max_calls, 0, 0.0

    def history(self, iccode, exch, interval, start, end):
        """Candles for [start, end] (dates), fetched in chunks; returns DataFrame ts, opn, hgh, low, cls, vol."""
        frames, d = [], start
        while d <= end:
            e = min(d + timedelta(days=CHUNK_DAYS[interval] - 1), end)
            if self.calls >= self.max_calls:
                raise StopRun(f"call budget of {self.max_calls} used")
            wait = CALL_GAP_SEC - (time.time() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.time()
            self.calls += 1
            try:
                df = self.b.call("historical_v2", interval=interval, stock_code=iccode, exchange_code=exch,
                                 product_type="cash", from_date=f"{d:%Y-%m-%d}T09:15:00.000Z",
                                 to_date=f"{e:%Y-%m-%d}T15:30:00.000Z")
            except Exception as ex:
                msg = str(ex)
                if any(w in msg.lower() for w in ("limit", "too many", "throttl", "exceeded")):
                    raise StopRun(f"Breeze refused more calls: {msg[:150]}")
                if "session" in msg.lower() or "login" in msg.lower():
                    raise StopRun(f"Breeze session problem: {msg[:150]} - run libs\\login.bat {PROFILE}")
                raise
            if isinstance(df, pd.DataFrame) and not df.empty:
                frames.append(df)
            d = e + timedelta(days=1)
        if not frames:
            return pd.DataFrame(columns=["ts", "opn", "hgh", "low", "cls", "vol"])
        df = pd.concat(frames, ignore_index=True)
        out = pd.DataFrame({"ts": pd.to_datetime(df["dt"]),
                            "opn": pd.to_numeric(df["open"], errors="coerce"),
                            "hgh": pd.to_numeric(df["high"], errors="coerce"),
                            "low": pd.to_numeric(df["low"], errors="coerce"),
                            "cls": pd.to_numeric(df["close"], errors="coerce"),
                            "vol": pd.to_numeric(df.get("volume"), errors="coerce") if "volume" in df else None})
        out = out.dropna(subset=["cls"]).drop_duplicates("ts").sort_values("ts").reset_index(drop=True)
        if interval != "1day":
            out = out.set_index("ts").between_time("09:15", "15:29").reset_index()
        return out


# ---------------------------------------------------------------- candles
def build(df5, minutes):
    """Combine 5-minute candles into `minutes` candles anchored at 09:15 each day."""
    if df5.empty:
        return df5
    d = df5.copy()
    day = d["ts"].dt.normalize()
    since = (d["ts"] - day - pd.Timedelta(hours=9, minutes=15)).dt.total_seconds() // 60
    d["bar"] = day + pd.Timedelta(hours=9, minutes=15) + pd.to_timedelta((since // minutes) * minutes, unit="m")
    out = d.groupby("bar").agg(opn=("opn", "first"), hgh=("hgh", "max"), low=("low", "min"),
                               cls=("cls", "last"), vol=("vol", "sum")).reset_index()
    return out.rename(columns={"bar": "ts"})


# ---------------------------------------------------------------- symbols and codes
def nifty50_stocks():
    """Nifty 50 symbols (NSE codes) from NIFTY50_FILE; returns (symbols, file date)."""
    if not NIFTY50_FILE.exists():
        raise SystemExit(f"Nifty 50 list not found: {NIFTY50_FILE} - run  market universe  (or fix NIFTY50_FILE)")
    df = pd.read_csv(NIFTY50_FILE, dtype=str)
    df.columns = [c.strip().lower() for c in df.columns]
    if "series" in df.columns:
        df = df[df["series"].str.strip().str.upper().isin(["EQ", ""]) | df["series"].isna()]
    syms = sorted({s.strip().upper() for s in df["symbol"].dropna() if s.strip()} - set(INDICES))
    when = datetime.fromtimestamp(NIFTY50_FILE.stat().st_mtime).strftime("%d-%b-%Y")
    return syms, when


def load_codes():
    if not CODES_FILE.exists():
        return {}
    with open(CODES_FILE, newline="", encoding="utf-8") as f:
        return {r["nsecode"]: (r["iccode"], r["exch"]) for r in csv.DictReader(f)}


def save_codes(codes):
    CODES_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(CODES_FILE, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["nsecode", "iccode", "exch"])
        for k in sorted(codes):
            w.writerow([k, *codes[k]])


def resolve_code(bz, nse, codes):
    """NSE code -> (ICICI code, exchange). Cached in Agent/data/ic_codes.csv."""
    if nse in IC_CODE_OVERRIDES:
        return IC_CODE_OVERRIDES[nse], INDICES.get(nse, ([], "NSE"))[1]
    if nse in codes:
        return codes[nse]
    if nse in INDICES:                                  # try candidates with a small daily call
        cands, exch = INDICES[nse]
        for c in cands:
            if not bz.history(c, exch, "1day", date.today() - timedelta(days=10), date.today()).empty:
                codes[nse] = (c, exch)
                return codes[nse]
        raise LookupError(f"no ICICI code found (tried {', '.join(cands)}) - set it in IC_CODE_OVERRIDES")
    r = bz.b.call("names", raw=True, exchange_code="NSE", stock_code=nse)   # local lookup, not an API call
    ic = (r or {}).get("isec_stock_code") if isinstance(r, dict) else None
    if not ic:
        raise LookupError("Breeze name lookup found no ICICI code - set it in IC_CODE_OVERRIDES")
    codes[nse] = (ic, "NSE")
    return codes[nse]


# ---------------------------------------------------------------- database
def last_ts(cur, nse):
    cur.execute(f"SELECT tf, MAX(ts) FROM {TABLE} WHERE src = %s AND nsecode = %s GROUP BY tf", (SRC, nse))
    return {int(tf): ts for tf, ts in cur.fetchall()}


def replace(cur, nse, ic, exch, tf, df, from_day):
    """Delete this symbol's tf candles from from_day on, then insert df."""
    cur.execute(f"DELETE FROM {TABLE} WHERE src=%s AND nsecode=%s AND tf=%s AND ts >= %s",
                (SRC, nse, tf, datetime.combine(from_day, datetime.min.time())))
    if df.empty:
        return 0
    rows = [(SRC, nse, ic, exch, tf, r.ts.to_pydatetime(), _n(r.opn), _n(r.hgh), _n(r.low), _n(r.cls),
             None if pd.isna(r.vol) else int(r.vol)) for r in df.itertuples()]
    sql = (f"INSERT INTO {TABLE} (src, nsecode, iccode, exch, tf, ts, opn, hgh, low, cls, vol) "
           "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)")
    for i in range(0, len(rows), 5000):
        cur.executemany(sql, rows[i:i + 5000])
    return len(rows)


def _n(v):
    return None if pd.isna(v) else round(float(v), 2)


# ---------------------------------------------------------------- one symbol
def split_check(bz, ic, exch):
    """Largest day-to-day close move (%) over the last SPLIT_DAYS daily candles, with its date."""
    d = bz.history(ic, exch, "1day", date.today() - timedelta(days=SPLIT_DAYS * 3 + 10), date.today())
    if len(d) < 2:
        return 0.0, None
    d = d.tail(SPLIT_DAYS + 1).reset_index(drop=True)
    moves = (d["cls"].pct_change() * 100).iloc[1:]
    i = moves.abs().idxmax()
    return float(moves[i]), d.loc[i, "ts"].date()


def sync_symbol(bz, conn, nse, ic, exch, full):
    cur = conn.cursor()
    today = date.today()
    have = {} if full else last_ts(cur, nse)
    note = ""
    if have and SPLIT_DAYS > 0:
        move, when = split_check(bz, ic, exch)
        if abs(move) > SPLIT_MOVE_PCT:
            note = f"split/bonus? {when:%d-%b} close {move:+.1f}% -> full re-download"
            have = {}
    if not have:
        cur.execute(f"DELETE FROM {TABLE} WHERE src=%s AND nsecode=%s", (SRC, nse))
        conn.commit()

    def start_for(tf):
        first = today - pd.DateOffset(months=HISTORY_MONTHS[tf])
        return have[tf].date() if tf in have else first.date()

    counts = {}
    s1 = start_for(1)
    df1 = bz.history(ic, exch, "1minute", s1, today)
    s5 = min([start_for(5)] + [start_for(t) for t in BUILT_FROM_5MIN])
    df5 = bz.history(ic, exch, "5minute", s5, today)
    # all downloads done for this symbol - write in one transaction
    counts[1] = replace(cur, nse, ic, exch, 1, df1, s1)
    counts[5] = replace(cur, nse, ic, exch, 5, df5[df5["ts"].dt.date >= start_for(5)], start_for(5))
    for tf in BUILT_FROM_5MIN:
        st = start_for(tf)
        counts[tf] = replace(cur, nse, ic, exch, tf, build(df5[df5["ts"].dt.date >= st], tf), st)
    conn.commit()
    return counts, ("full" if not have else f"from {min(s1, s5):%d-%b}"), note


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description="ICICI Breeze intraday candles -> stockdata.tblcm_min")
    ap.add_argument("--sym", help="Comma-separated NSE codes (default: all F&O stocks + indices)")
    ap.add_argument("--full", action="store_true", help="Re-download the full history")
    ap.add_argument("--max-calls", type=int, default=MAX_CALLS, help=f"Stop after this many Breeze calls (default {MAX_CALLS})")
    ap.add_argument("--no-index", action="store_true", help="Skip the indices")
    a = ap.parse_args()

    conn = sdata.getConn()
    cur = conn.cursor()
    cur.execute(DDL)
    conn.commit()
    stocks, list_dt = nifty50_stocks()
    syms = ([] if a.no_index else list(INDICES)) + stocks
    if a.sym:
        want = [s.strip().upper() for s in a.sym.split(",") if s.strip()]
        syms = [s for s in want]
    print(f"Breeze intraday -> stockdata.{TABLE} | src={SRC} | {len(syms)} symbols "
          f"(Nifty 50 list of {list_dt}: {len(stocks)} stocks) | history: 1m {HISTORY_MONTHS[1]} months, others {HISTORY_MONTHS[5]} months")

    bz = Breeze(a.max_calls)
    codes = load_codes()
    done, failed, t_all = 0, [], time.time()
    stopped = ""
    try:
        for i, nse in enumerate(syms, 1):
            t0 = time.time()
            try:
                ic, exch = resolve_code(bz, nse, codes)
                counts, how, note = sync_symbol(bz, conn, nse, ic, exch, a.full)
                done += 1
                print(f"  [{i:>3}/{len(syms)}] {nse:<12} {ic:<10} {how:<11} 1m {counts[1]:>6,}  5m {counts[5]:>5,}  "
                      f"15/30/60/240 {counts[15]:>4,}/{counts[30]:>4,}/{counts[60]:>4,}/{counts[240]:>3,}  "
                      f"{time.time() - t0:5.1f}s" + (f"  {note}" if note else ""))
            except StopRun:
                raise
            except Exception as e:
                conn.rollback()
                failed.append(nse)
                print(f"  [{i:>3}/{len(syms)}] {nse:<12} FAILED: {str(e)[:160]}")
    except StopRun as e:
        stopped = str(e)
    finally:
        save_codes(codes)

    print(f"\nDone {done}, failed {len(failed)}, left {len(syms) - done - len(failed)} | Breeze calls {bz.calls} | "
          f"{(time.time() - t_all) / 60:.1f} min")
    if failed:
        print(f"Failed: {', '.join(failed)}")
    if stopped:
        print(f"Stopped: {stopped}. Run again (tomorrow if it was the daily limit) - it continues where it left off.")
    return 1 if failed or stopped else 0


if __name__ == "__main__":
    _sys.exit(main())
