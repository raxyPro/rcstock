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
import time
import warnings
# pandas warns on every read_sql with a raw mysql connection; the reads work fine.
warnings.filterwarnings("ignore", message="pandas only supports SQLAlchemy")

tr=cfg.getTradnigRange()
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

    
        
    def _fetch_yahoo_data(self, symbol, start_date=None):
        try:
            if start_date:
                df = yf.download(symbol, start=start_date, auto_adjust=False, progress=False)
            else:
                df = yf.download(symbol, period="max", auto_adjust=False, progress=False)
        except Exception as e:
            print(f"Yahoo fetch failed for {symbol}: {e}")
            return pd.DataFrame()

        if df.empty:
            print(f"No data returned for {symbol}")
            return pd.DataFrame()

        df = df.copy().reset_index()
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = ["_".join([str(c) for c in col if c]) for col in df.columns]

        rename_map = {}
        for col in df.columns:
            col_str = str(col).lower()
            if col_str.startswith("date"):
                rename_map[col] = "dt"
            elif col_str.startswith("open"):
                rename_map[col] = "opn"
            elif col_str.startswith("high"):
                rename_map[col] = "hgh"
            elif col_str.startswith("low"):
                rename_map[col] = "low"
            elif col_str.startswith("close"):
                rename_map[col] = "cls"
            elif col_str.startswith("adj close"):
                continue
            elif col_str.startswith("volume"):
                rename_map[col] = "vol"

        df = df.rename(columns=rename_map)
        for required in ["dt", "opn", "hgh", "low", "cls", "vol"]:
            if required not in df.columns:
                df[required] = None

        df["dt"] = pd.to_datetime(df["dt"], errors="coerce").dt.date
        for c in ["opn", "hgh", "low", "cls", "vol"]:
            if c in df.columns:
                df[c] = pd.to_numeric(df[c], errors="coerce")
        df = df.dropna(subset=["dt", "cls"], how="any")
        df = df[["dt", "opn", "hgh", "low", "cls", "vol"]]
        return df

    @staticmethod
    def _get_last_yahoo_dt(cnx, sym: str):
        with cnx.cursor() as cur:
            cur.execute("SELECT MAX(dt) FROM tblyahoo WHERE sym=%s", (sym,))
            row = cur.fetchone()
            return row[0] if row and row[0] else None

    @staticmethod
    def _get_latest_yahoo_trade_dt(symbol: str):
        try:
            df = yf.download(symbol, period="7d", interval="1d", auto_adjust=False, progress=False)
        except Exception as e:
            print(f"Yahoo latest-date fetch failed for {symbol}: {e}")
            return None
        if df is None or df.empty:
            return None
        df = df.reset_index()
        if "Date" in df.columns:
            dt = pd.to_datetime(df["Date"], errors="coerce").dt.date.max()
        else:
            dt = pd.to_datetime(df.iloc[:, 0], errors="coerce").dt.date.max()
        return dt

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
        symbols = symbols or {

            # =========================
            # INDICES
            # =========================
            "NIFTY": "^NSEI",
            "BANKNIFTY": "^NSEBANK",
            "NIFTY_AUTO": "^CNXAUTO",
            "NIFTY_IT": "^CNXIT",
            "NIFTY_FMCG": "^CNXFMCG",
            "NIFTY_METAL": "^CNXMETAL",
            "NIFTY_PHARMA": "^CNXPHARMA",
            "NIFTY_PSU_BANK": "^CNXPSUBANK",

            # =========================
            # NIFTY 50 STOCKS
            # =========================
            "ADANIENT": "ADANIENT.NS",
            "ADANIPORTS": "ADANIPORTS.NS",
            "APOLLOHOSP": "APOLLOHOSP.NS",
            "ASIANPAINT": "ASIANPAINT.NS",
            "AXISBANK": "AXISBANK.NS",
            "BAJAJ_AUTO": "BAJAJ-AUTO.NS",
            "BAJFINANCE": "BAJFINANCE.NS",
            "BAJAJFINSV": "BAJAJFINSV.NS",
            "BPCL": "BPCL.NS",
            "BHARTIARTL": "BHARTIARTL.NS",
            "BRITANNIA": "BRITANNIA.NS",
            "CIPLA": "CIPLA.NS",
            "COALINDIA": "COALINDIA.NS",
            "DIVISLAB": "DIVISLAB.NS",
            "DRREDDY": "DRREDDY.NS",
            "EICHERMOT": "EICHERMOT.NS",
            "GRASIM": "GRASIM.NS",
            "HCLTECH": "HCLTECH.NS",
            "HDFCBANK": "HDFCBANK.NS",
            "HDFCLIFE": "HDFCLIFE.NS",
            "HEROMOTOCO": "HEROMOTOCO.NS",
            "HINDALCO": "HINDALCO.NS",
            "HINDUNILVR": "HINDUNILVR.NS",
            "ICICIBANK": "ICICIBANK.NS",
            "INDUSINDBK": "INDUSINDBK.NS",
            "INFY": "INFY.NS",
            "ITC": "ITC.NS",
            "JSWSTEEL": "JSWSTEEL.NS",
            "KOTAKBANK": "KOTAKBANK.NS",
            "LT": "LT.NS",
            "LTIM": "LTIM.NS",
            "MARUTI": "MARUTI.NS",
            "NESTLEIND": "NESTLEIND.NS",
            "NTPC": "NTPC.NS",
            "ONGC": "ONGC.NS",
            "POWERGRID": "POWERGRID.NS",
            "RELIANCE": "RELIANCE.NS",
            "SBIN": "SBIN.NS",
            "SUNPHARMA": "SUNPHARMA.NS",
            "TATACONSUM": "TATACONSUM.NS",
            "TATAMOTORS": "TMPV.NS",
            "TATASTEEL": "TATASTEEL.NS",
            "TCS": "TCS.NS",
            "TECHM": "TECHM.NS",
            "TITAN": "TITAN.NS",
            "ULTRACEMCO": "ULTRACEMCO.NS",
            "UPL": "UPL.NS",
            "WIPRO": "WIPRO.NS",

            # =========================
            # YOUR EXISTING CUSTOM
            # =========================
            "DIXON": "DIXON.NS"
        }
        if not self.db.ensure_yahoo_table():
            return False

        with self.db.get_con() as cnx:
            if isinstance(symbols, dict):
                items = symbols.items()
            else:
                items = [(s.replace("^", ""), s) for s in symbols]

            for clean_sym, symbol in items:
                last_dt = self._get_last_yahoo_dt(cnx, clean_sym)
                latest_dt = self._get_latest_yahoo_trade_dt(symbol)

                if latest_dt and last_dt and latest_dt <= last_dt:
                    print(f"Yahoo {clean_sym}: up-to-date (last dt {last_dt})")
                    continue

                start_date = None
                if last_dt:
                    start_date = last_dt + timedelta(days=1)

                print(f"Yahoo {clean_sym}: fetching from {start_date or 'max'}")
                df = self._fetch_yahoo_data(symbol, start_date=start_date)
                if df.empty:
                    print(f"Skipped {symbol}: no new data")
                    continue

                inserted = self._upsert_yahoo(cnx, clean_sym, df)
                print(f"Upserted {inserted} rows for {clean_sym}")
        return True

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
    tdays = pd.to_datetime(pd.Series(cfg.getTradnigRange()), errors="coerce")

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
            print(f"{label}  file not found - run nse_fetch_missing.py")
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

    n=True
    if n:
        print(f"NSE EOD ingest | CM from {fmt_d(start_date)}, FO from {fmt_d(FO_START)}, to {fmt_d(end_date)}\n")
        processNSEFiles("CM")
        processNSEFiles("FO")
        validate_data()
    
    
    y=False
    if y:
        agent = NseMysqlAgent()
        res= agent.refresh_yahoo_data()
        print(res)
        agent.report_recent_counts()
    else:
        log("not Processing Yahoo")

    
