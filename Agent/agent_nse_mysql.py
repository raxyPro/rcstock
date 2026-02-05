"""
NSE Bhavcopy Importer (CM + FO) -> MySQL
Optimized for speed + stability:
- Fast import using pandas chunks (works directly on zip)
- UPSERT into tblcm / tblfo using UNIQUE keys
- Set-based FO calculations (no per-date loops)
- Minimal connections (one per import)

Requirements:
  pip install mysql-connector-python pandas numpy

NOTE:
- Your zip files must contain a single CSV, OR be directly readable by pandas with compression="zip".
- File names expected like: BhavCopy_NSE_CM_..._YYYYMMDD_...zip and BhavCopy_NSE_FO_..._YYYYMMDD_...zip
"""

import os
import shutil
from datetime import datetime, timedelta
import pandas as pd
import mysql.connector
import yfinance as yf


# -----------------------------
# CONFIG (EDIT THESE)
# -----------------------------
MYSQL_CONFIG = {
    "host": "localhost",
    "user": "rax",
    "password": "512",
    "database": "stockdata",
    "port": 3306,
}

# Folder containing your BhavCopy_NSE_*.zip files
NSE_FILES_DIR = r"C:\Users\Hp\ramsc-od\OneDrive\Data\nseFiles\2025"   # <-- CHANGE THIS


# -----------------------------
# DB CLIENT
# -----------------------------
class MySqlDb:
    def __init__(self, config=None):
        self.config = config or MYSQL_CONFIG

    def get_con(self):
        return mysql.connector.connect(
            host=self.config["host"],
            user=self.config["user"],
            password=self.config["password"],
            database=self.config["database"],
            port=int(self.config["port"]),
            autocommit=False,
        )

    @staticmethod
    def yahoo_table_ddl():
        return """
        CREATE TABLE IF NOT EXISTS tblyahoo (
            sym VARCHAR(32) NOT NULL,
            dt DATE NOT NULL,
            opn DOUBLE NULL,
            hgh DOUBLE NULL,
            low DOUBLE NULL,
            cls DOUBLE NULL,
            vol BIGINT NULL,
            PRIMARY KEY (sym, dt)
        )
        """

    def ensure_yahoo_table(self):
        try:
            with self.get_con() as cnx:
                with cnx.cursor() as cur:
                    cur.execute(self.yahoo_table_ddl())
                cnx.commit()
            return True
        except Exception as e:
            print("Error ensure_yahoo_table", str(e))
            return False


# -----------------------------
# AGENT
# -----------------------------
class NseMysqlAgent:
    def __init__(self, db_client: MySqlDb):
        self.db = db_client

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
        with self.db.get_con() as cnx:
            if self._is_imported(cnx, zip_name):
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

                with cnx.cursor() as cur:
                    cur.executemany(upsert_sql, rows)
                cnx.commit()

                total += len(rows)
                print(f"  inserted/updated {total}")

            self._log_file(cnx, zip_name, total)
            cnx.commit()
            print(f"[CM] Done: {zip_name} records={total}")

    # ---------- FO import ----------
    def import_fo_zip(self, directory_path: str, zip_name: str, chunksize: int = 100_000):
        """
        Import FO (derivatives) bhavcopy zip into tblfo using chunked UPSERT.
        Uses UNIQUE KEY (dt, cont) on tblfo (your pkey is INVISIBLE but still enforces uniqueness).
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
        upsert_sql = """
            INSERT INTO tblfo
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

                rows = list(mapped.itertuples(index=False, name=None))

                with cnx.cursor() as cur:
                    cur.executemany(upsert_sql, rows)
                cnx.commit()

                total += len(rows)
                print(f"  inserted/updated {total}")

            self._log_file(cnx, zip_name, total)
            cnx.commit()
            print(f"[FO] Done: {zip_name} records={total}")

    # ---------- FO calculations (set-based, fast) ----------
    def do_fo_calc(self):
        """
        Fast set-based calculation for ALL rows where calc is NULL or 'N'.
        Computes: dis, oprem, cprem, pl and sets calc='Y'
        Also normalizes opt where opt is NULL.
        """
        with self.db.get_con() as cnx:
            with cnx.cursor() as cur:
                # Normalize opt/stk where missing
                cur.execute("""
                    UPDATE tblfo
                    SET opt='XX', stk=0
                    WHERE (opt IS NULL OR opt='') AND (calc IS NULL OR calc='N')
                """)

                # Compute values
                cur.execute("""
                    UPDATE tblfo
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

            cnx.commit()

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

    # ---------- Process directory ----------
    def process_directory(self, directory_path: str):
        """
        Imports all BhavCopy_NSE_CM*.zip and BhavCopy_NSE_FO*.zip not present in tblfiles.
        Then runs FO calc once at end (fast).
        """
        files = sorted(os.listdir(directory_path))
        imported_any_fo = False

        for fname in files:
            if not fname.lower().endswith(".zip"):
                continue

            if fname.startswith("BhavCopy_NSE_CM"):
                self.import_cm_zip(directory_path, fname)

            elif fname.startswith("BhavCopy_NSE_FO"):
                self.import_fo_zip(directory_path, fname)
                imported_any_fo = True

        # run calc once after all FO imports
        if imported_any_fo:
            self.do_fo_calc()

    def verify_tblcm_tblfo_data(self,db, start_date_str="2025-08-01"):
        """
        Verifies data day-by-day for ALL trading days from start_date_str till today:
        1) tblcm: RELIANCE row exists for that dt
        2) tblfo: NIFTY future row exists for that dt for the *next expiry* (nearest expdt >= dt)

        Assumptions:
        - db is your MySqlDb instance with db.get_con()
        - You have ac.getTradnigRange() exactly as provided (returns list[date])
        - tblfo.cont contains futures instrument name, and we detect NIFTY futures using:
            cont LIKE '%NIFTY%' AND cont NOT LIKE '%BANKNIFTY%' AND cont NOT LIKE '%FINNIFTY%'
            and opt is NULL or '' or 'XX' (since futures typically have OptnTp blank)
        - expiry is stored in tblfo.expdt
        """
        import agent_config as ac
        from datetime import datetime, date

        def _to_date(s: str) -> date:
            return datetime.strptime(s, "%Y-%m-%d").date()

        start_dt = _to_date(start_date_str)
        trading_days = [d for d in ac.getTradnigRange() if d >= start_dt]
        if not trading_days:
            print("No trading days found from", start_date_str)
            return

        print(f"Checking {len(trading_days)} trading days from {trading_days[0]} to {trading_days[-1]}")

        missing_cm = []   # list of (dt, reason)
        missing_fo = []   # list of (dt, next_exp, reason)

        with db.get_con() as cnx:
            with cnx.cursor() as cur:
                for dt in trading_days:
                    dt_str = dt.strftime("%Y-%m-%d")

                    # -------------------------
                    # 1) CM check: RELIANCE exists
                    # -------------------------
                    cur.execute(
                        """
                        SELECT 1
                        FROM tblcm
                        WHERE dt=%s AND sym='RELIANCE'
                        LIMIT 1
                        """,
                        (dt_str,),
                    )
                    if cur.fetchone() is None:
                        missing_cm.append((dt_str, "RELIANCE missing in tblcm"))

                    # -------------------------
                    # 2) FO check: NIFTY FUT exists for NEXT expiry
                    #    next expiry = MIN(expdt) where expdt >= dt and it is a NIFTY futures row
                    # -------------------------
                    cur.execute(
                        """
                        SELECT MIN(expdt)
                        FROM tblfo
                        WHERE dt=%s
                        AND expdt IS NOT NULL
                        AND cont LIKE '%%NIFTY%%'
                        AND cont NOT LIKE '%%BANKNIFTY%%'
                        AND cont NOT LIKE '%%FINNIFTY%%'
                        AND (opt IS NULL OR opt='' OR opt='XX')
                        """,
                        (dt_str,),
                    )
                    row = cur.fetchone()
                    next_exp = row[0] if row else None

                    if next_exp is None:
                        missing_fo.append((dt_str, None, "No NIFTY FUT rows found (cannot determine next expiry)"))
                        continue

                    # confirm that at least one NIFTY FUT price row exists for that exact next_exp
                    cur.execute(
                        """
                        SELECT 1
                        FROM tblfo
                        WHERE dt=%s
                        AND expdt=%s
                        AND cont LIKE '%%NIFTY%%'
                        AND cont NOT LIKE '%%BANKNIFTY%%'
                        AND cont NOT LIKE '%%FINNIFTY%%'
                        AND (opt IS NULL OR opt='' OR opt='XX')
                        AND cls IS NOT NULL
                        LIMIT 1
                        """,
                        (dt_str, next_exp),
                    )
                    if cur.fetchone() is None:
                        missing_fo.append((dt_str, next_exp.strftime("%Y-%m-%d"), "NIFTY FUT for next expiry missing/cls NULL"))

        # -------------------------
        # Print summary
        # -------------------------
        print("\n========= SUMMARY =========")
        print("Missing tblcm (RELIANCE):", len(missing_cm))
        print("Missing tblfo (NIFTY FUT next expiry):", len(missing_fo))

        if missing_cm:
            print("\n--- Missing tblcm (first 50) ---")
            for r in missing_cm[:50]:
                print(r)

        if missing_fo:
            print("\n--- Missing tblfo (first 50) ---")
            for r in missing_fo[:50]:
                print(r)

        return {
            "missing_cm": missing_cm,
            "missing_fo": missing_fo,
            "checked_days": len(trading_days),
            "from": trading_days[0].strftime("%Y-%m-%d"),
            "to": trading_days[-1].strftime("%Y-%m-%d"),
        }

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
if __name__ == "__main__":
    db = MySqlDb(MYSQL_CONFIG)
    agent = NseMysqlAgent(db)
    n=True
    if n:
        print("Processing Nifty Files")
        agent.process_directory(NSE_FILES_DIR)
        report = agent.verify_tblcm_tblfo_data(db, start_date_str="2025-08-01")
        print(report)
    else:
        print("Not Processing Nifty Files")
    y=True
    if y:
        res= agent.refresh_yahoo_data()
        print(res)
        agent.report_recent_counts()
    else:
        print("not Processing Yahoo")

    
