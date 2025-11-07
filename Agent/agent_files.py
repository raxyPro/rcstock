from datetime import date
from pathlib import Path
import pandas as pd
import agent_config as ac
import os
import sqlite3

def load_ic_files_fno_trade(f):
    fl=ac.download_folder / f
    df=pd.read_csv(fl)
    print(df.head())
    # Connect to the SQLite database
    dbpath=ac.data_dir + '\\master\\brkfiles.db'
    print("DB Path",dbpath)
    conn = sqlite3.connect(dbpath)
    cursor = conn.cursor()

    for _, row in df.iterrows():
        oref = row.get('Order Ref.', None)
        print(oref)
        if oref is None:
            continue  # Skip if Order No is missing

        # Check if order id exists
        cursor.execute("SELECT 1 FROM ictradefo WHERE oref = ?", (oref,))
        if cursor.fetchone():
            continue  # Skip if already exists

        # Insert into the table
        cursor.execute("""
            INSERT INTO ictradefo (
            tdate, cont, exg, act, qty, ltp, avg, val, oref,
            stt, trnch, sduty, sebitc, brk, stb, totch
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            row.get('Trade Date'),
            row.get('Contract Descriptor'),
            row.get('Exch'),
            row.get('Action'),
            row.get('Qty'),
            row.get('LTP'),
            row.get('Price'),
            row.get('Value'),
            row.get('Order Ref.'),
            row.get('Securities Transaction Tax-STT'),
            row.get('Transaction Charges'),
            row.get('Stamp Duty'),
            row.get('SEBI Turnover Charges'),
            row.get('Brokerage'),
            row.get('Service Tax On Brokerage'),
            row.get('Total Charges')
        ))

    conn.commit()
    conn.close()
    print("FNO Trade data loaded into database")
    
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
        if f.startswith ('8511223688_FNOTradeBook'):
            print("FNO Transaction Files",f)
            load_ic_files_fno_trade(f)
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
            dst_dir = os.path.join(dfld, "pdf")
            os.makedirs(dst_dir, exist_ok=True)
            dst_path = os.path.join(dst_dir, f)
            if os.path.exists(dst_path):
                os.remove(dst_path)
            os.rename(src_path, dst_path)
            print(f"Moved {f} to {dst_path}")
        except Exception as e:
            print(f"Error processing PDF file {f}: {e}")

print("check if daily files are downloaded for the month")

t=ac.getTradnigRange()
p=ac.data_dir + "nseFiles/2025"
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
