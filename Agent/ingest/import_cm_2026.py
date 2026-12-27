# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------
import os
import glob
import time
import pandas as pd
import srv_mysql as sdata

NSE_FILES_DIR = os.getenv("NSE_FILES_DIR", r"C:\Users\Hp\ramsc-od\OneDrive\Data\nseFiles")
FOLDER_2026 = os.path.join(NSE_FILES_DIR, "2026")

USECOLS = [
    "TradDt",
    "TckrSymb",
    "SctySrs",
    "ISIN",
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

UPSERT_SQL = """
    INSERT INTO tblcm
      (dt, sym, ss, isin, opn, hgh, low, cls, lst, pcls, stlcls, tvol, tval, notrn)
    VALUES
      (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    ON DUPLICATE KEY UPDATE
      isin=VALUES(isin),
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


def import_file(cnx, filepath: str) -> int:
    comp = "zip" if filepath.lower().endswith(".zip") else None
    df = pd.read_csv(filepath, compression=comp, usecols=USECOLS)

    df["TradDt"] = pd.to_datetime(df["TradDt"], errors="coerce").dt.date
    df["TckrSymb"] = df["TckrSymb"].astype(str).str.strip()
    df["SctySrs"] = df["SctySrs"].fillna("NA").astype(str).str.strip()
    df["ISIN"] = df["ISIN"].where(pd.notna(df["ISIN"]), None)

    num_cols = [
        "OpnPric", "HghPric", "LwPric", "ClsPric", "LastPric",
        "PrvsClsgPric", "SttlmPric", "TtlTradgVol", "TtlTrfVal",
        "TtlNbOfTxsExctd",
    ]
    for c in num_cols:
        df[c] = pd.to_numeric(df[c], errors="coerce")

    mapped = df[USECOLS].astype(object).where(pd.notna(df), None)
    rows = list(mapped.itertuples(index=False, name=None))

    with cnx.cursor() as cur:
        cur.executemany(UPSERT_SQL, rows)
        cur.execute(
            """
            INSERT INTO tblfiles (fname, idate, recs)
            VALUES (%s, CURDATE(), %s)
            ON DUPLICATE KEY UPDATE recs=VALUES(recs), idate=VALUES(idate)
            """,
            (os.path.basename(filepath), len(rows)),
        )
    cnx.commit()
    return len(rows)


def main():
    patterns = [
        os.path.join(FOLDER_2026, "BhavCopy_NSE_CM_*.zip"),
        os.path.join(FOLDER_2026, "BhavCopy_NSE_CM_*.csv"),
    ]
    files = sorted({p for pat in patterns for p in glob.glob(pat)})

    if not files:
        print(f"No BhavCopy_NSE_CM files found in {FOLDER_2026}")
        return

    print(f"Importing {len(files)} CM file(s) from {FOLDER_2026} -> tblcm...")
    t0 = time.time()
    total_rows = 0

    with sdata.getConn() as cnx:
        for i, fp in enumerate(files, 1):
            t_f = time.time()
            fname = os.path.basename(fp)
            try:
                cnt = import_file(cnx, fp)
                total_rows += cnt
                print(f"[{i:>3}/{len(files)}] {fname} | {cnt:,} rows | {time.time() - t_f:.2f}s")
            except Exception as e:
                print(f"[{i:>3}/{len(files)}] {fname} | FAILED: {e}")

    print(f"\nDone: {len(files)} files, {total_rows:,} rows upserted in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
