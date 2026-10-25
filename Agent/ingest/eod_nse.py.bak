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
tr=cfg.getTradnigRange()
start_date="2025-08-01" # Start date for 
end_date = tr[-1]
print(start_date,end_date)


# Folder containing your BhavCopy_NSE_*.zip files
DOWNLOAD_DIR = os.getenv("DOWNLOAD_DIR", str(cfg.download_folder))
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
            print(f"[CM] Already imported: {zip_name}")
            return

        print(f"[CM] Importing: {zip_name}")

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
            print(f"  inserted/updated {total}")

        self._log_file(conn, zip_name, total)
        conn.commit()
        print(f"[CM] Done: {zip_name} records={total}")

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
                return

            print(f"[FO] Importing: {zip_name}")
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
                print(f"  inserted/updated {total}")

            self.do_fo_calc(STAGE_FO_TABLE, cnx, update_fodates=False)
            inserted = self._insert_stage_fo_to_stock(cnx)
            self._log_file(cnx, zip_name, total)
            cnx.commit()
            print(f"[FO] Done: {zip_name} staged_records={total} inserted_to_stock={inserted}")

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
                print("[FO] Calculation done")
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

        print(f"{datetime.now()} [FO] Merging staged  FO data into {TARGET_FO_TABLE} using INSERT IGNORE on unique(dt, cont)")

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

        print(f"{datetime.now()} [FO] Merged {inserted} new rows into {TARGET_FO_TABLE}")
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
    import srv_config as cfg
    tdays = cfg.getTradnigRange()
    df1 = pd.DataFrame(tdays, columns=["dt"])
    df1["dt"] = pd.to_datetime(df1["dt"], errors="coerce")
    cutoff = pd.Timestamp("2025-08-01")
    df1 = df1.loc[df1["dt"] >= cutoff].copy()

    # Import routines may leave the module-level connection unusable after
    # processing files. Open a fresh connection for validation queries.
    with sdata.getConn() as validation_conn:
        sql = "select distinct dt from tblcm where dt >= '2025-08-01' order by dt desc;"
        cm_dates = pd.read_sql(sql, validation_conn)

        sql = "select distinct dt from tblfo where dt >= '2025-08-01' order by dt desc;"
        fo_dates = pd.read_sql(sql, validation_conn)

    #print(df2.head(20))
    print("missing CM Days")
    missing_days = df1[~df1['dt'].isin(cm_dates['dt'])]
    if missing_days.empty:
        print("No missing CM days")
    else:
        print(missing_days)

    #print(df2.head(20))
    print("missing FO Days")
    missing_days = df1[~df1['dt'].isin(fo_dates['dt'])]
    if missing_days.empty:
        print("No missing FO days")
    else:
        print(missing_days)

def processNSEFiles(ftype):

    load_live_count=True
    if load_live_count:
        if ftype=="CM":
            sql = "select dt,count(*) as recs from tblcm group by dt"
        elif ftype=="FO":
            sql = "select dt,count(*) as recs from tblfo group by dt"
        else:
            print("Invalid file type {ftype} should be CM or FO..exiting.")
            return 
        conn = sdata.getConn()
        dfdt=pd.read_sql(sql,conn)
        dfdt.to_csv(str(agent_env.OUTPUT_DIR / f'{ftype}.csv'))

    
    df=pd.read_csv(str(agent_env.OUTPUT_DIR / f'{ftype}.csv'))
    d_cm = dict(zip(df['dt'], df['recs']))

    print(f"Checking {ftype} Files")
    nsefiles=[]
    for t in tr:
        fmt = '%Y-%m-%d'
        #d=datetime.strptime(t, format_string)
        #print(type(t),type(datetime(2025,7,31)))
        if t > date(2025,7,31):
            
            d=t.strftime(fmt)
            if d in d_cm:
                rec=d_cm[d]
                #print(f"data for {t} exists {rec} ")
            else:
                fmt1 = '%Y%m%d'
                d1=t.strftime(fmt1)
                f=f"BhavCopy_NSE_{ftype}_0_0_0_{d1}_F_0000.csv.zip"
                print(f"data for {t} missing {f}")
                nsefiles.append(f)
            #exit(1)


    import shutil

    for f in nsefiles:
        #BhavCopy_NSE_CM_0_0_0_20260320_F_0000.csv
        #BhavCopy_NSE_FO_0_0_0_20250918_F_0000.csv
        p1=DOWNLOAD_DIR+"\\"+f
        exists_in_download_dir=os.path.exists(p1)
        y1=f[22:26]
        nse_dir=NSE_FILES_DIR + "\\" + y1 + "\\"
        p2=nse_dir+"\\"+f
        
        exists_in_nse_dir=os.path.exists(p2)
        if exists_in_download_dir:
            shutil.move (p1,nse_dir)
            print(f"Found {f} in {DOWNLOAD_DIR} moved to {NSE_FILES_DIR}") 
        elif exists_in_nse_dir:
            print(f"Found {f} in {NSE_FILES_DIR}") 
        else:
            print(f"{f} not found anywhere")

    agent = NseMysqlAgent()
    for f in nsefiles:
        #BhavCopy_NSE_CM_0_0_0_20260320_F_0000.csv
        
        y1=f[22:26]
        nse_dir=NSE_FILES_DIR + "\\" + y1 + "\\"
        p2=nse_dir+"\\"+f
        
        exists_in_nse_dir=os.path.exists(p2)
        if exists_in_nse_dir:
            #print(f"Loading CM Data for {f}")
            
            if ftype=="CM":
                agent.import_cm_zip(nse_dir,f)
            if ftype=="FO":
                agent.import_fo_zip(nse_dir,f)
            
            

if __name__ == "__main__":

    n=True
    if n:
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
        print("not Processing Yahoo")

    
