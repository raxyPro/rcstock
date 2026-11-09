# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------
import os
import shutil
from datetime import datetime, timedelta,date
import pandas as pd
import srv_mysql as sdata
import yfinance as yf

import srv_config as cfg
import subprocess
import sys
import time
import warnings
# pandas warns on every read_sql with a raw mysql connection; the reads work fine.
warnings.filterwarnings("ignore", message="pandas only supports SQLAlchemy")

tr=cfg.getTradnigRange()
# Special sessions (Diwali Muhurat Sunday, Budget-day Saturday ...) are not in the calendar above:
# add any day of the last 10 on which NIFTY actually traded per Yahoo 5-minute data.
from srv_tradedays import extra_trading_days
tr = sorted(set(tr) | set(extra_trading_days(tr)))
start_date="2025-08-01" # Start date for CM
end_date = tr[-1]

# Set EOD_VERBOSE=1 to see the detailed per-chunk / per-step messages again.
VERBOSE = os.getenv("EOD_VERBOSE", "") == "1"

def log(*args):
    if VERBOSE:
        print(*args)

def fmt_d(d):
    return pd.Timestamp(d).strftime("%d-%b-%Y")


# Folder containing your BhavCopy_NSE_*.zip files
DOWNLOAD_DIR = os.getenv("DOWNLOAD_DIR", str(cfg.download_folder))
FO_START = "2026-01-01"  # tblfo holds FO data from this date only; older FO is archived in files
NSE_FILES_DIR = os.getenv("NSE_FILES_DIR", r"C:\Users\Hp\ramsc-od\OneDrive\Data\nseFiles")

conn = sdata.getConn()



# ---------- Yahoo symbol list: key indices + the members of the market universe's index lists ----------
MARKET_DIR = agent_env.RCSTOCK_DIR / "market"
INDEX_CSV_DIR = MARKET_DIR / "data" / "index_csv"          # written by  market universe
YAHOO_INDEX_LISTS = [c.strip().upper() for c in os.getenv("YAHOO_INDEX_LISTS", "NIFTY50,NIFTY500").split(",") if c.strip()]
# tblyahoo name -> Yahoo ticker. Names kept as they were so the existing history continues.
KEY_INDICES = {
    "NIFTY": "^NSEI",
    "BANKNIFTY": "^NSEBANK",
    "FINNIFTY": "NIFTY_FIN_SERVICE.NS",
    "NIFTY500": "^CRSLDX",
    "INDIAVIX": "^INDIAVIX",
    "NIFTY_AUTO": "^CNXAUTO",
    "NIFTY_IT": "^CNXIT",
    "NIFTY_FMCG": "^CNXFMCG",
    "NIFTY_METAL": "^CNXMETAL",
    "NIFTY_PHARMA": "^CNXPHARMA",
    "NIFTY_PSU_BANK": "^CNXPSUBANK",
    "NIFTY_REALTY": "^CNXREALTY",
    "NIFTY_ENERGY": "^CNXENERGY",
}
EXTRA_SYMBOLS = {"DIXON": "DIXON.NS"}                       # always fetched, whether or not in an index list
YAHOO_BATCH = 100                                           # tickers per Yahoo request


def refresh_universe(codes=YAHOO_INDEX_LISTS):
    """Bring the index member lists up to date with the market module (market universe).
    It keeps a saved list for 7 days, so on most days this only reads files."""
    script = MARKET_DIR / "run.py"
    if not script.exists():
        print(f"Universe  market\\run.py not found - using the saved lists in {INDEX_CSV_DIR}")
        return
    t0 = time.time()
    r = subprocess.run([sys.executable, str(script), "universe", "--index", ",".join(codes)], cwd=str(MARKET_DIR),
                       capture_output=True, text=True)
    lines = [l for l in (r.stdout + r.stderr).splitlines() if l.strip()]
    for l in lines:
        log("   market:", l)
    parts = []
    for c in codes:
        f = INDEX_CSV_DIR / f"{c}.csv"
        if f.exists():
            n = max(0, sum(1 for _ in open(f, encoding="utf-8-sig")) - 1)
            parts.append(f"{c} {n} (list of {datetime.fromtimestamp(f.stat().st_mtime):%d-%b-%Y})")
        else:
            parts.append(f"{c} no list")
    status = "" if r.returncode == 0 else "  - market universe failed: " + (lines[-1] if lines else f"exit {r.returncode}")
    print(f"Universe  {', '.join(parts)}  ({time.time() - t0:.1f}s){status}")


def yahoo_universe():
    """{tblyahoo name: Yahoo ticker} = key indices + members of YAHOO_INDEX_LISTS + EXTRA_SYMBOLS."""
    syms = dict(KEY_INDICES)
    for code in YAHOO_INDEX_LISTS:
        f = INDEX_CSV_DIR / f"{code}.csv"
        if not f.exists():
            print(f"  {code}: no member list in {INDEX_CSV_DIR} - run  market universe")
            continue
        df = pd.read_csv(f)
        col = next((c for c in df.columns if str(c).strip().lower() == "symbol"), None)
        if col is None:
            continue
        for sym in df[col].dropna().astype(str).str.strip().str.upper():
            if sym and not sym.startswith("DUMMY"):
                syms.setdefault(sym.replace("-", "_"), f"{sym}.NS")   # BAJAJ-AUTO -> BAJAJ_AUTO (as before)
    for k, v in EXTRA_SYMBOLS.items():
        syms.setdefault(k, v)
    return syms


STAGE_FO_TABLE = "rctemp.tblfo"
TARGET_FO_TABLE = "stockdata.tblfo"


class NseMysqlAgent:
    def __init__(self):
        # Keep legacy call-sites using `self.db.get_con()` working.
        self.db = self

    def get_con(self):
        return sdata.getConn()

    # ---------- helpers ----------
    def _is_imported(self, cnx, fname: str) -> bool:
        with cnx.cursor() as cur:
            cur.execute("SELECT 1 FROM tblfiles WHERE fname=%s LIMIT 1", (fname,))
            return cur.fetchone() is not None

    def _log_file(self, cnx, fname: str, recs: int):
        with cnx.cursor() as cur:
            cur.execute(
                """
                INSERT INTO tblfiles (fname, idate, recs)
                VALUES (%s, CURDATE(), %s)
                ON DUPLICATE KEY UPDATE recs=VALUES(recs), idate=VALUES(idate)
                """,
                (fname, recs),
            )

    @staticmethod
    def _zip_path(directory_path: str, zip_name: str) -> str:
        return os.path.join(directory_path, zip_name)

    @staticmethod
    def _to_date_safe(s):
        return pd.to_datetime(s, errors="coerce").dt.date

    def ensure_yahoo_table(self):
        create_sql = """
            CREATE TABLE IF NOT EXISTS tblyahoo (
                dt DATE NOT NULL,
                opn DECIMAL(18,4) NULL,
                hgh DECIMAL(18,4) NULL,
                low DECIMAL(18,4) NULL,
                cls DECIMAL(18,4) NULL,
                vol BIGINT NULL,
                sym VARCHAR(64) NOT NULL,
                UNIQUE KEY uq_tblyahoo_dt_sym (dt, sym)
            ) ENGINE=InnoDB
        """
        with self.db.get_con() as cnx:
            with cnx.cursor() as cur:
                cur.execute(create_sql)
            cnx.commit()
        return True

    # ---------- CM import ----------
    def import_cm_zip(self, directory_path: str, zip_name: str, chunksize: int = 100_000):
        """
        Import CM (cash market) bhavcopy zip into tblcm using chunked UPSERT.
        Uses UNIQUE KEY (dt, sym, ss) to avoid duplicates.
        """
        zip_path = self._zip_path(directory_path, zip_name)

        # minimal columns only
        usecols = [
            "TradDt",
            "TckrSymb",
            "SctySrs",
            "OpnPric",
            "HghPric",
            "LwPric",
            "ClsPric",
            "LastPric",
            "PrvsClsgPric",
            "SttlmPric",
            "TtlTradgVol",
            "TtlTrfVal",
            "TtlNbOfTxsExctd",
        ]

        upsert_sql = """
            INSERT INTO tblcm
              (dt, sym, ss, opn, hgh, low, cls, lst, pcls, stlcls, tvol, tval, notrn)
            VALUES
              (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON DUPLICATE KEY UPDATE
              opn=VALUES(opn),
              hgh=VALUES(hgh),
              low=VALUES(low),
              cls=VALUES(cls),
              lst=VALUES(lst),
              pcls=VALUES(pcls),
              stlcls=VALUES(stlcls),
              tvol=VALUES(tvol),
              tval=VALUES(tval),
              notrn=VALUES(notrn)
        """

        total = 0
        if self._is_imported(conn, zip_name):
            log(f"[CM] Already imported: {zip_name}")
            return None

        log(f"[CM] Importing: {zip_name}")

        for chunk in pd.read_csv(zip_path, compression="zip", usecols=usecols, chunksize=chunksize):
            # clean NaN -> None
            chunk = chunk.where(pd.notna(chunk), None)

            # Ensure dt is DATE (python date)
            # Incoming is usually "YYYY-MM-DD" already, but we normalize:
            chunk["TradDt"] = pd.to_datetime(chunk["TradDt"], errors="coerce").dt.date

            # Coerce numeric columns safely
            num_cols = [
                "OpnPric",
                "HghPric",
                "LwPric",
                "ClsPric",
                "LastPric",
                "PrvsClsgPric",
                "SttlmPric",
                "TtlTradgVol",
                "TtlTrfVal",
                "TtlNbOfTxsExctd",
            ]
            for c in num_cols:
                if c in chunk.columns:
                    chunk[c] = pd.to_numeric(chunk[c], errors="coerce")

            # Build rows quickly
            rows = list(
                chunk.itertuples(index=False, name=None)
            )
            # rows currently are in order of usecols; map to insert order
            # (TradDt, TckrSymb, SctySrs, OpnPric, ...)
            # Convert missing values to None, which mysql.connector sends as SQL NULL.
            # Also convert NumPy scalar values to native Python types.
            with conn.cursor() as cur:
                rows = [
                    tuple(
                        None if pd.isna(value)
                        else value.item() if hasattr(value, "item")
                        else value
                        for value in row
                    )
                    for row in rows
                ]
                cur.executemany(upsert_sql, rows)
            conn.commit()

            total += len(rows)
            log(f"  inserted/updated {total}")

        self._log_file(conn, zip_name, total)
        conn.commit()
        log(f"[CM] Done: {zip_name} records={total}")
        return total

    # ---------- FO import ----------
    def import_fo_zip(self, directory_path: str, zip_name: str, chunksize: int = 100_000):
        """
        Import FO bhavcopy zip into staging table (rctemp.tblfo), then merge into stockdata.tblfo.
        Staging is truncated before every import.
        """
        zip_path = self._zip_path(directory_path, zip_name)

        usecols = [
            "TradDt",
            "TckrSymb",
            "FinInstrmNm",
            "NewBrdLotQty",
            "XpryDt",
            "StrkPric",
            "OptnTp",
            "OpnPric",
            "HghPric",
            "LwPric",
            "ClsPric",
            "LastPric",
            "PrvsClsgPric",
            "UndrlygPric",
            "SttlmPric",
            "OpnIntrst",
            "ChngInOpnIntrst",
            "TtlTradgVol",
            "TtlTrfVal",
            "TtlNbOfTxsExctd",
        ]

        # dt + cont unique: ON DUPLICATE KEY UPDATE keeps latest values
        truncate_sql = f"TRUNCATE TABLE {STAGE_FO_TABLE}"

        upsert_sql = f"""
            INSERT INTO {STAGE_FO_TABLE}
              (dt, sym, cont, lot, expdt, stk, opt, opn, hgh, low, cls, lst, pcls,
               cash, stlcls, oi, chg_oi, tvol, tval, notrn, calc)
            VALUES
              (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,
               %s,%s,%s,%s,%s,%s,%s,'N')
            ON DUPLICATE KEY UPDATE
              sym=VALUES(sym),
              lot=VALUES(lot),
              expdt=VALUES(expdt),
              stk=VALUES(stk),
              opt=VALUES(opt),
              opn=VALUES(opn),
              hgh=VALUES(hgh),
              low=VALUES(low),
              cls=VALUES(cls),
              lst=VALUES(lst),
              pcls=VALUES(pcls),
              cash=VALUES(cash),
              stlcls=VALUES(stlcls),
              oi=VALUES(oi),
              chg_oi=VALUES(chg_oi),
              tvol=VALUES(tvol),
              tval=VALUES(tval),
              notrn=VALUES(notrn),
              calc='N'
        """

        total = 0
        with self.db.get_con() as cnx:
            if self._is_imported(cnx, zip_name):
                log(f"[FO] Already imported (in tblfiles): {zip_name}")
                return None

            log(f"[FO] Importing: {zip_name}")
            with cnx.cursor() as cur:
                cur.execute(truncate_sql)

            for chunk in pd.read_csv(zip_path, compression="zip", usecols=usecols, chunksize=chunksize):
                chunk = chunk.where(pd.notna(chunk), None)

                chunk["TradDt"] = pd.to_datetime(chunk["TradDt"], errors="coerce").dt.date
                chunk["XpryDt"] = pd.to_datetime(chunk["XpryDt"], errors="coerce").dt.date

                # Coerce numeric columns safely
                num_cols = [
                    "NewBrdLotQty",
                    "StrkPric",
                    "OpnPric",
                    "HghPric",
                    "LwPric",
                    "ClsPric",
                    "LastPric",
                    "PrvsClsgPric",
                    "UndrlygPric",
                    "SttlmPric",
                    "OpnIntrst",
                    "ChngInOpnIntrst",
                    "TtlTradgVol",
                    "TtlTrfVal",
                    "TtlNbOfTxsExctd",
                ]
                for c in num_cols:
                    if c in chunk.columns:
                        chunk[c] = pd.to_numeric(chunk[c], errors="coerce")

                # Map your CSV columns -> tblfo columns:
                # dt      = TradDt
                # sym     = TckrSymb
                # cont    = FinInstrmNm
                # lot     = NewBrdLotQty
                # expdt   = XpryDt
                # stk     = StrkPric
                # opt     = OptnTp
                # cash    = UndrlygPric
                mapped = chunk[
                    [
                        "TradDt",
                        "TckrSymb",
                        "FinInstrmNm",
                        "NewBrdLotQty",
                        "XpryDt",
                        "StrkPric",
                        "OptnTp",
                        "OpnPric",
                        "HghPric",
                        "LwPric",
                        "ClsPric",
                        "LastPric",
                        "PrvsClsgPric",
                        "UndrlygPric",
                        "SttlmPric",
                        "OpnIntrst",
                        "ChngInOpnIntrst",
                        "TtlTradgVol",
                        "TtlTrfVal",
                        "TtlNbOfTxsExctd",
                    ]
                ]

                # Keep SQL NULLs as Python None. A float column can retain NaN
                # even after ``where(..., None)`` because pandas preserves its
                # numeric dtype; mysql-connector then emits NaN as bare SQL.
                mapped = mapped.astype(object).where(pd.notna(mapped), None)
                rows = list(mapped.itertuples(index=False, name=None))

                with cnx.cursor() as cur:
                    cur.executemany(upsert_sql, rows)
                cnx.commit()

                total += len(rows)
                log(f"  inserted/updated {total}")

            self.do_fo_calc(STAGE_FO_TABLE, cnx, update_fodates=False)
            inserted = self._insert_stage_fo_to_stock(cnx)
            self._log_file(cnx, zip_name, total)
            cnx.commit()
            log(f"[FO] Done: {zip_name} staged_records={total} inserted_to_stock={inserted}")
            return total, inserted

    # ---------- FO calculations (set-based, fast) ----------
    def do_fo_calc(self, table_name: str = TARGET_FO_TABLE, cnx=None, update_fodates: bool = True):
        """
        Fast set-based calculation for ALL rows where calc is NULL or 'N'.
        Computes: dis, oprem, cprem, pl and sets calc='Y'
        Also normalizes opt where opt is NULL.
        """
        def _run(conn):
            with conn.cursor() as cursor:
                cursor.execute(f"""
                    UPDATE {table_name}
                    SET opt='XX', stk=0
                    WHERE (opt IS NULL OR opt='') AND (calc IS NULL OR calc='N')
                """)

                # Compute values
                cursor.execute(f"""
                    UPDATE {table_name}
                    SET
                      dis = CASE
                        WHEN opt='CE' THEN ((stk - cash) / NULLIF(cash, 0)) * 100
                        WHEN opt='PE' THEN ((cash - stk) / NULLIF(cash, 0)) * 100
                        ELSE 0
                      END,
                      oprem = lot * opn,
                      cprem = lot * cls,
                      pl    = (lot * cls) - (lot * opn),
                      calc  = 'Y'
                    WHERE (calc IS NULL OR calc='N')
                """)

        if cnx is not None:
            _run(cnx)
            cnx.commit()
            if not update_fodates:
                log("[FO] Calculation done")
                return
            return

        with self.db.get_con() as conn:
            _run(conn)
            conn.commit()

        # Optional: rebuild tblfodates (kept from your logic)
        # NOTE: tblfodates must exist; if not, comment this section.
        # Optional: rebuild tblfodates (comment out if you don't have tblfodates)
        try:
            with self.db.get_con() as cnx2:
                with cnx2.cursor() as cur2:
                    cur2.execute("DELETE FROM tblfodates;")
                    cur2.execute("""
                        INSERT IGNORE INTO tblfodates (expdt, dt)
                        SELECT DISTINCT expdt, dt
                        FROM tblfo
                        WHERE sym='RELIANCE'
                        ORDER BY expdt, dt;
                    """)
                cnx2.commit()
        except Exception as e:
            print("tblfodates update skipped (table may not exist):", e)


        print("[FO] Calculation done")

    def _insert_stage_fo_to_stock(self, cnx):

        log(f"{datetime.now()} [FO] Merging staged  FO data into {TARGET_FO_TABLE} using INSERT IGNORE on unique(dt, cont)")

        insert_sql = f"""
            INSERT IGNORE INTO {TARGET_FO_TABLE}
            (dt, sym, cont, lot, expdt, stk, opt, opn, hgh, low, cls, lst, pcls,
            cash, stlcls, oi, chg_oi, tvol, tval, notrn, calc, dis, oprem, cprem, pl)
            SELECT
            s.dt, s.sym, s.cont, s.lot, s.expdt, s.stk, s.opt, s.opn, s.hgh, s.low, s.cls, s.lst, s.pcls,
            s.cash, s.stlcls, s.oi, s.chg_oi, s.tvol, s.tval, s.notrn, s.calc, s.dis, s.oprem, s.cprem, s.pl
            FROM {STAGE_FO_TABLE} s
        """

        with cnx.cursor() as cursor:
            cursor.execute(insert_sql)
            inserted = cursor.rowcount or 0

        log(f"{datetime.now()} [FO] Merged {inserted} new rows into {TARGET_FO_TABLE}")
        return inserted

    # ---------- Process directory ----------
    def process_directory(self, directory_path: str):
        """
        Imports all BhavCopy_NSE_CM*.zip and BhavCopy_NSE_FO*.zip not present in tblfiles.
        FO files are loaded via staging and deduplicated into stockdata.tblfo.
        """
        files = sorted(os.listdir(directory_path))

        for fname in files:
            if not fname.lower().endswith(".zip"):
                continue

            if fname.startswith("BhavCopy_NSE_CM"):
                self.import_cm_zip(directory_path, fname)

            elif fname.startswith("BhavCopy_NSE_FO"):
                self.import_fo_zip(directory_path, fname)
                pass

    
        
    @staticmethod
    def _yahoo_frame(df: pd.DataFrame) -> pd.DataFrame:
        """yfinance OHLCV frame (one ticker) -> dt, opn, hgh, low, cls, vol."""
        if df is None or df.empty:
            return pd.DataFrame(columns=["dt", "opn", "hgh", "low", "cls", "vol"])
        df = df.copy()
        if isinstance(df.columns, pd.MultiIndex):           # (Price, Ticker) from a one-ticker download
            df.columns = [c[0] for c in df.columns]
        df = df.reset_index()
        names = {"date": "dt", "datetime": "dt", "open": "opn", "high": "hgh", "low": "low", "close": "cls", "volume": "vol"}
        df = df.rename(columns={c: names[str(c).lower()] for c in df.columns if str(c).lower() in names})
        for col in ["dt", "opn", "hgh", "low", "cls", "vol"]:
            if col not in df.columns:
                df[col] = None
        df["dt"] = pd.to_datetime(df["dt"], errors="coerce").dt.date
        for col in ["opn", "hgh", "low", "cls", "vol"]:
            df[col] = pd.to_numeric(df[col], errors="coerce")
        df = df.dropna(subset=["dt", "cls"])
        df["vol"] = df["vol"].fillna(0).astype("int64")
        df = df.astype(object).where(pd.notna(df), None)  # NaN -> NULL for MySQL
        return df[["dt", "opn", "hgh", "low", "cls", "vol"]]

    def _yahoo_download(self, tickers, start=None):
        """One yfinance call for many tickers -> {ticker: frame}. start=None means the full history."""
        kw = dict(auto_adjust=False, progress=False, group_by="ticker", threads=True)
        try:
            raw = yf.download(list(tickers), start=start, **kw) if start else yf.download(list(tickers), period="max", **kw)
        except Exception as e:  # noqa: BLE001
            print(f"    Yahoo download failed: {e}")
            return {}
        out = {}
        if raw is None or raw.empty:
            return out
        for t in tickers:
            try:
                if isinstance(raw.columns, pd.MultiIndex):
                    lv0 = raw.columns.get_level_values(0)
                    sub = raw[t] if t in lv0 else raw.xs(t, level=1, axis=1)
                else:                                          # a single ticker came back flat
                    sub = raw
                out[t] = self._yahoo_frame(sub.dropna(how="all"))
            except KeyError:
                out[t] = self._yahoo_frame(None)
        return out

    @staticmethod
    def _upsert_yahoo(cnx, sym: str, df: pd.DataFrame):
        if df.empty:
            return 0
        rows = list(
            df.itertuples(index=False, name=None)
        )
        sql = """
        INSERT INTO tblyahoo (dt, opn, hgh, low, cls, vol, sym)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE
          opn=VALUES(opn),
          hgh=VALUES(hgh),
          low=VALUES(low),
          cls=VALUES(cls),
          vol=VALUES(vol)
        """
        with cnx.cursor() as cur:
            cur.executemany(sql, [(r[0], r[1], r[2], r[3], r[4], r[5], sym) for r in rows])
        cnx.commit()
        return len(rows)

    def refresh_yahoo_data(self, symbols=None):
        """Daily candles from Yahoo into tblyahoo. Default list: key indices + current members of
        YAHOO_INDEX_LISTS (market universe) + EXTRA_SYMBOLS."""
        symbols = symbols or yahoo_universe()
        if not self.db.ensure_yahoo_table():
            return False
        items = list(symbols.items()) if isinstance(symbols, dict) else [(t.replace("^", ""), t) for t in symbols]
        t0 = time.time()

        with self.db.get_con() as cnx:
            with cnx.cursor() as cur:
                cur.execute("SELECT sym, MAX(dt) FROM tblyahoo GROUP BY sym")
                last = {r[0]: r[1] for r in cur.fetchall()}
            have = [(s_, t) for s_, t in items if last.get(s_)]
            new = [(s_, t) for s_, t in items if not last.get(s_)]
            print(f"Yahoo  {len(items)} symbols -> tblyahoo")

            frames = {}
            # symbols with history: grouped by their last stored day (read again, so a part-day candle from a
            # run during market hours is corrected), YAHOO_BATCH tickers per request
            groups = {}
            for s_, t in have:
                groups.setdefault(last[s_], []).append(t)
            for start, tickers in sorted(groups.items()):
                for i in range(0, len(tickers), YAHOO_BATCH):
                    chunk = tickers[i:i + YAHOO_BATCH]
                    log(f"  from {start}: {len(chunk)} symbols")
                    frames.update(self._yahoo_download(chunk, start=start))
            if new:                                            # never loaded: the full history
                print(f"  {len(new)} new symbol(s): loading their full history (first time only)")
                for i in range(0, len(new), 25):
                    frames.update(self._yahoo_download([t for _, t in new[i:i + 25]]))

            updated, current, failed = [], 0, []
            for s_, t in items:
                df = frames.get(t)
                if df is None or df.empty:
                    failed.append(s_)
                    continue
                if last.get(s_):
                    df = df[df["dt"] >= last[s_]]
                new_days = int((df["dt"] > last[s_]).sum()) if last.get(s_) else len(df)
                self._upsert_yahoo(cnx, s_, df)
                if new_days:
                    updated.append((s_, new_days, df["dt"].max()))
                else:
                    current += 1

        if len(updated) > 15 and not VERBOSE:                  # the usual day: everything moved one day on
            by = {}
            for s_, n, to in updated:
                by.setdefault((n, to), []).append(s_)
            for (n, to), names in sorted(by.items(), key=lambda kv: -len(kv[1])):
                more = f" ... (+{len(names) - 6})" if len(names) > 6 else ""
                print(f"    {len(names):>4} symbols  +{n:,} day(s)  to {fmt_d(to)}   {', '.join(names[:6])}{more}")
        else:
            for s_, n, to in updated:
                print(f"    {s_:<16} +{n:>5,} day(s)  to {fmt_d(to)}")
        if failed:
            print(f"    no data from Yahoo: {', '.join(failed)}")
        print(f"  {len(updated)} updated, {current} already up to date, {len(failed)} failed  ({time.time() - t0:.1f}s)")
        return not failed

    def report_recent_counts(self):
        with self.db.get_con() as cnx:
            with cnx.cursor() as cur:
                print("\n[VERIFY] Last 5 trading days counts - tblyahoo (NIFTY)")
                cur.execute("""
                    SELECT dt, COUNT(*) AS cnt
                    FROM tblyahoo
                    WHERE sym='NIFTY'
                    GROUP BY dt
                    ORDER BY dt DESC
                    LIMIT 5
                """)
                for dt, cnt in cur.fetchall():
                    print(f"{dt}  {cnt}")

                print("\n[VERIFY] Last 5 trading days counts - tblfo (NIFTY futures)")
                cur.execute("""
                    SELECT dt, COUNT(*) AS cnt
                    FROM tblfo
                    WHERE cont LIKE '%%NIFTY%%'
                      AND cont NOT LIKE '%%BANKNIFTY%%'
                      AND cont NOT LIKE '%%FINNIFTY%%'
                      AND (opt IS NULL OR opt='' OR opt='XX')
                    GROUP BY dt
                    ORDER BY dt DESC
                    LIMIT 5
                """)
                for dt, cnt in cur.fetchall():
                    print(f"{dt}  {cnt}")

# -----------------------------
# MAIN
# -----------------------------
def validate_data():
    """Compare the trading calendar with the dates actually in tblcm / tblfo."""
    tdays = pd.to_datetime(pd.Series(tr), errors="coerce")      # calendar + Yahoo special sessions

    with sdata.getConn() as validation_conn:
        cm_dates = pd.read_sql(
            f"select distinct dt from tblcm where dt >= '{start_date}'", validation_conn)
        fo_dates = pd.read_sql(
            f"select distinct dt from tblfo where dt >= '{FO_START}'", validation_conn)

    print("\nValidation")
    ok = True
    for name, start, have in (("CM", start_date, cm_dates), ("FO", FO_START, fo_dates)):
        # MySQL returns datetime.date; compare as Timestamps on both sides.
        have = set(pd.to_datetime(have["dt"]))
        expected = tdays[tdays >= pd.Timestamp(start)]
        missing = [d for d in expected if d not in have]
        span = f"{fmt_d(start)} .. {fmt_d(expected.max())}"
        if not missing:
            print(f"  {name}  complete   {span}  ({len(expected)} trading days)")
        else:
            ok = False
            shown = ", ".join(fmt_d(d) for d in missing[:10])
            more = f" (+{len(missing) - 10} more)" if len(missing) > 10 else ""
            print(f"  {name}  MISSING {len(missing)} of {len(expected)} days: {shown}{more}")
    return ok


def processNSEFiles(ftype):
    """Find trading days not yet in the DB, locate their bhavcopy zips and load them."""
    if ftype not in ("CM", "FO"):
        print(f"Invalid file type {ftype}: should be CM or FO")
        return

    table = "tblcm" if ftype == "CM" else "tblfo"
    conn = sdata.getConn()
    dfdt = pd.read_sql(f"select dt, count(*) as recs from {table} group by dt", conn)
    dfdt.to_csv(str(agent_env.OUTPUT_DIR / f"{ftype}.csv"))
    loaded_days = set(pd.to_datetime(dfdt["dt"]).dt.strftime("%Y-%m-%d"))

    start = date.fromisoformat(start_date if ftype == "CM" else FO_START)
    todo = [t for t in tr if t >= start and t.strftime("%Y-%m-%d") not in loaded_days]

    if not todo:
        print(f"{ftype}  up to date")
        return
    print(f"{ftype}  {len(todo)} day(s) to load")

    agent = NseMysqlAgent()
    for t in todo:
        f = f"BhavCopy_NSE_{ftype}_0_0_0_{t.strftime('%Y%m%d')}_F_0000.csv.zip"
        nse_dir = os.path.join(NSE_FILES_DIR, t.strftime("%Y"))
        p1 = os.path.join(DOWNLOAD_DIR, f)
        p2 = os.path.join(nse_dir, f)
        label = f"    {fmt_d(t)}"
        note = ""

        if not os.path.exists(p2) and os.path.exists(p1):
            os.makedirs(nse_dir, exist_ok=True)
            shutil.move(p1, p2)
            note = "  (moved from Downloads)"
        if not os.path.exists(p2):
            print(f"{label}  file not found - run  python libs\\nse_fetch_missing.py")
            continue

        t0 = time.time()
        try:
            if ftype == "CM":
                res = agent.import_cm_zip(nse_dir, f)
            else:
                res = agent.import_fo_zip(nse_dir, f)
        except Exception as e:
            print(f"{label}  FAILED: {e}")
            continue
        secs = time.time() - t0

        if res is None:
            print(f"{label}  skipped - listed in tblfiles but not in {table}")
        elif ftype == "CM":
            print(f"{label}  {res:>8,} rows  {secs:5.1f}s{note}")
        else:
            staged, merged = res
            print(f"{label}  {staged:>8,} rows  (merged {merged:,})  {secs:5.1f}s{note}")


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Daily EOD load: NSE CM + FO bhavcopies, then Yahoo daily candles (tblyahoo).")
    ap.add_argument("--yahoo-only", action="store_true", help="only the Yahoo update")
    ap.add_argument("--no-yahoo", action="store_true", help="only the NSE CM / FO files")
    ap.add_argument("--no-universe", action="store_true", help="do not refresh the index member lists first")
    a = ap.parse_args()

    if not a.yahoo_only:
        print(f"NSE EOD ingest | CM from {fmt_d(start_date)}, FO from {fmt_d(FO_START)}, to {fmt_d(end_date)}\n")
        processNSEFiles("CM")
        processNSEFiles("FO")
        validate_data()

    if not a.no_yahoo:
        print()
        if not a.no_universe:
            refresh_universe()
        agent = NseMysqlAgent()
        agent.refresh_yahoo_data()
        if VERBOSE:
            agent.report_recent_counts()
