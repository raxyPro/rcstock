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
for f in files:
    if f.endswith('.csv'):
        if f.startswith ('8511223688_FNOTradeBook'):
            print("FNO Transaction Files",f)
            load_ic_files_fno_trade(f)
            new_file=get_new_file(dfld,f)
            file_path = os.path.join(dfld, f)
            os.rename(file_path, os.path.join(ac.data_dir + "\\download-copy\\", new_file))

