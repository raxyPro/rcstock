# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------
#sort the files in download folder into subfolders based on file type and also load the fno trade files into mysql database
from datetime import date
from pathlib import Path
import pandas as pd
import srv_config as ac
import os
import sqlite3

import srv_mysql as asql
conn=asql.get_mysql_conn()


def categorize_download_file(filename: str) -> str:
    ext = os.path.splitext(filename)[1].lower()
    if ext in {".pdf", ".doc", ".docx", ".txt", ".rtf", ".md", ".odt"}:
        return "docs"
    if ext in {".exe", ".msi", ".bat", ".cmd", ".lnk"}:
        return "applications"
    if ext in {".zip", ".rar", ".7z", ".tar", ".gz"}:
        return "archives"
    if ext in {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".svg"}:
        return "images"
    if ext in {".mp3", ".wav", ".flac", ".m4a", ".aac"}:
        return "audio"
    if ext in {".mp4", ".mkv", ".avi", ".mov", ".webm"}:
        return "video"
    if ext in {".csv", ".tsv", ".xls", ".xlsx", ".db", ".sqlite", ".sqlite3"}:
        return "data"
    if ext in {".py", ".js", ".ts", ".html", ".css", ".json", ".xml", ".yml", ".yaml"}:
        return "code"
    return "other"

def unique_dest_path(dst_dir: str, filename: str) -> str:
    name, ext = os.path.splitext(filename)
    candidate = os.path.join(dst_dir, filename)
    counter = 1
    while os.path.exists(candidate):
        candidate = os.path.join(dst_dir, f"{name}_{counter}{ext}")
        counter += 1
    return candidate

def sweep_download_folder(dfld: str):
    summary = {}
    for entry in os.listdir(dfld):
        src_path = os.path.join(dfld, entry)
        if os.path.isdir(src_path):
            continue
        category = categorize_download_file(entry)
        dst_dir = os.path.join(dfld, category)
        os.makedirs(dst_dir, exist_ok=True)
        dst_path = unique_dest_path(dst_dir, entry)
        os.rename(src_path, dst_path)
        summary.setdefault(category, []).append(entry)
    return summary

def report_download_folder(dfld: str, categories: list[str]):
    print("Download folder summary by category")
    for category in categories:
        cat_dir = os.path.join(dfld, category)
        if not os.path.exists(cat_dir):
            print(f"{category}: 0")
            continue
        files = [f for f in os.listdir(cat_dir) if os.path.isfile(os.path.join(cat_dir, f))]
        print(f"{category}: {len(files)}")
        if files:
            print(", ".join(sorted(files)))

def load_ic_files_fno_trade_mysql(f, conn):
    fl = ac.download_folder / f
    df = pd.read_csv(fl)
    print(df.head())
    
    # --- Normalize ---
    df["Trade Date"] = pd.to_datetime(df["Trade Date"], format="%d-%b-%Y", errors="coerce")
    missing_dates = df["Trade Date"].isna()
    if missing_dates.any():
        df.loc[missing_dates, "Trade Date"] = pd.to_datetime(
            df.loc[missing_dates, "Trade Date"],
            format="%d-%b-%y",
            errors="coerce",
        )
    df["Trade Date"] = df["Trade Date"].dt.date.astype("string")

    df["Order Ref."] = df["Order Ref."].astype("string").str.strip()
    df = df[df["Trade Date"].notna()].copy()
    if "Action" in df.columns:
        df["Action"] = df["Action"].astype("string").str.strip()
        df = df[df["Action"].isin(["Buy", "Sell"])].copy()

    num_cols = [
        "Qty", "LTP", "Price", "Value",
        "Securities Transaction Tax-STT", "Transaction Charges", "Stamp Duty",
        "SEBI Turnover Charges", "Brokerage", "Service Tax On Brokerage", "Total Charges"
    ]
    for c in num_cols:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0)

    def none_if_nat(value):
        return None if pd.isna(value) else value

    rows = [
        (
            none_if_nat(row["Trade Date"]),
            none_if_nat(row.get("Contract Descriptor")),
            none_if_nat(row.get("Exch")),
            none_if_nat(row.get("Action")),
            int(row.get("Qty", 0)),
            float(row.get("LTP", 0)),
            float(row.get("Price", 0)),
            float(row.get("Value", 0)),
            none_if_nat(row.get("Order Ref.")),

            float(row.get("Securities Transaction Tax-STT", 0)),
            float(row.get("Transaction Charges", 0)),
            float(row.get("Stamp Duty", 0)),
            float(row.get("SEBI Turnover Charges", 0)),
            float(row.get("Brokerage", 0)),
            float(row.get("Service Tax On Brokerage", 0)),
            float(row.get("Total Charges", 0)),
        )
        for _, row in df.iterrows()
    ]

    if not rows:
        print("No valid rows to insert/update")
        return

    sql = """
    INSERT INTO ictradefo
    (tdate, cont, exg, act, qty, ltp, avg, val, oref,
     stt, trnch, sduty, sebitc, brk, stb, totch)
    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,
            %s,%s,%s,%s,%s,%s,%s)
    ON DUPLICATE KEY UPDATE
        -- Patch charges ONLY if existing is 0 and incoming > 0
        stt   = IF(stt   = 0 AND VALUES(stt)   > 0, VALUES(stt),   stt),
        trnch = IF(trnch = 0 AND VALUES(trnch) > 0, VALUES(trnch), trnch),
        sduty = IF(sduty = 0 AND VALUES(sduty) > 0, VALUES(sduty), sduty),
        sebitc= IF(sebitc= 0 AND VALUES(sebitc)> 0, VALUES(sebitc),sebitc),
        brk   = IF(brk   = 0 AND VALUES(brk)   > 0, VALUES(brk),   brk),
        stb   = IF(stb   = 0 AND VALUES(stb)   > 0, VALUES(stb),   stb),
        totch = IF(totch = 0 AND VALUES(totch) > 0, VALUES(totch), totch),

        -- Optional: keep other fields updated too (safe)
        tdate = COALESCE(VALUES(tdate), tdate),
        cont  = COALESCE(VALUES(cont), cont),
        exg   = COALESCE(VALUES(exg), exg),
        act   = COALESCE(VALUES(act), act),
        qty   = COALESCE(VALUES(qty), qty),
        ltp   = COALESCE(VALUES(ltp), ltp),
        avg   = COALESCE(VALUES(avg), avg),
        val   = COALESCE(VALUES(val), val)
    """

    cur = conn.cursor()
    cur.executemany(sql, rows)
    conn.commit()
    cur.close()

    print(f"Inserted/Patched trades: {len(rows)} (duplicates updated only for missing charges)")
    
def get_new_file(fld, f):
    file_path = os.path.join(fld, f)
    mtime = str(int(os.path.getmtime(file_path)))
    with open(file_path, 'r', encoding='utf-8') as fp:
        num_lines = sum(1 for _ in fp)
    name, ext = os.path.splitext(f)
    new_file = f"{name}_{mtime}_{num_lines}{ext}"
    counter = 1
    dst_dir = os.path.join(ac.data_dir, "download-copy")
    dst_path = os.path.join(dst_dir, new_file)
    while os.path.exists(dst_path):
        new_file = f"{name}_{mtime}_{num_lines}_{counter}{ext}"
        dst_path = os.path.join(dst_dir, new_file)
        counter += 1
    return new_file

dfld=ac.download_folder
files=os.listdir(dfld)
print("Processing Files in download folder",)
for f in files:

    if f.lower().endswith('.csv'):
        if f.startswith ('8511223688_FNOTradeBook'):  #ICFNO
            print("FNO Transaction Files",f)
            load_ic_files_fno_trade_mysql(f,conn)
            new_file=get_new_file(dfld,f)
            file_path = os.path.join(dfld, f)
            os.rename(file_path, os.path.join(ac.data_dir + "\\download-copy\\", new_file))

    if f.lower().endswith('.csv') or f.lower().endswith('csv.zip'):
        if f.startswith('BhavCopy'):
            print("Bhav Copy", f)
            # Move file from dfld to ac.data_dir + "\\nseFiles\\2025"
            src_path = os.path.join(dfld, f)
            dst_dir = ac.data_dir + "\\nseFiles\\2025"
            dst_path = os.path.join(dst_dir, f)
            if os.path.exists(dst_path):
                os.remove(src_path)
                print(f"{f} already exists in destination. Source removed.")
            else:
                os.rename(src_path, dst_path)
                print(f"Moved {f} to {dst_path}")
    if f.lower().endswith('.pdf'):
        try:
            print("PDF File", f)
            src_path = os.path.join(dfld, f)
            dst_dir = os.path.join(dfld, "docs")
            os.makedirs(dst_dir, exist_ok=True)
            dst_path = os.path.join(dst_dir, f)
            if os.path.exists(dst_path):
                os.remove(dst_path)
            os.rename(src_path, dst_path)
            print(f"Moved {f} to {dst_path}")
        except Exception as e:
            print(f"Error processing PDF file {f}: {e}")

def check_daily_bhav_files():
    print("check if daily files are downloaded for the month")

    t = ac.getTradnigRange()
    p = ac.data_dir + "nseFiles/2025"
    records = []
    for d in t:
        date_str = d.strftime("%Y%m%d")
        files = [
            f"BhavCopy_NSE_FO_0_0_0_{date_str}_F_0000.csv.zip",
            f"BhavCopy_NSE_CM_0_0_0_{date_str}_F_0000.csv.zip",
            f"BhavCopy_BSE_CM_0_0_0_{date_str}_F_0000.csv"
        ]
        exists = []
        for fname in files:
            fpath = Path(p) / fname
            exists.append("Yes" if fpath.exists() else "No")
        records.append({
            "date": d,
            "nse_fo": exists[0],
            "nse_cm": exists[1],
            "bse_cm": exists[2]
        })
    pd.set_option("display.max_columns", None)
    pd.set_option("display.max_rows", None)
    df = pd.DataFrame(records)
    # Ensure 'date' column is datetime type
    df['date'] = pd.to_datetime(df['date'])
    # Filter for current month and year only
    cur_month = date.today().month
    cur_year = date.today().year
    last_month = cur_month - 1 if cur_month > 1 else 12
    last_month_year = cur_year if cur_month > 1 else cur_year - 1

    df_cur_last_month = df[
        ((df['date'].dt.month == cur_month) & (df['date'].dt.year == cur_year)) |
        ((df['date'].dt.month == last_month) & (df['date'].dt.year == last_month_year))
    ]
    # Show only if any of the columns (except 'date') has 'No'
    mask = (df_cur_last_month.drop(columns=['date']) == 'No').any(axis=1)
    df_cur_last_month = df_cur_last_month.copy()
    df_cur_last_month.loc[:, 'day'] = df_cur_last_month['date'].dt.day_name()
    filtered = df_cur_last_month[mask]
    if filtered.empty:
        print("All files are downloaded for the current and previous month")
        print(df_cur_last_month.tail(10))
    else:
        print("Some files are missing for the current and previous month")
        print(filtered.tail(20))
    return df_cur_last_month


def main():
    global SWEEP, category, category_order, moved, sweep_summary
    SWEEP=False
    if SWEEP:
        check_daily_bhav_files()

        print("Sweeping and summarizing download folder")
        category_order = ["docs", "applications", "archives", "images", "audio", "video", "data", "code", "other"]
        sweep_summary = sweep_download_folder(str(dfld))
        print("Sweep moved files:")
        for category in category_order:
            moved = sweep_summary.get(category, [])
            print(f"{category}: {len(moved)}")

    print("Processing Completed")
    #report_download_folder(str(dfld), category_order)


if __name__ == "__main__":
    main()
