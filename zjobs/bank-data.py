import pandas as pd
from datetime import datetime

import pystock_conf  as pc


# ---------- CONFIG ----------
CSV_FILE = r"C:\Users\Hp\ramsc-od\OneDrive\fy2026\icicibank\ic73.xls"
# ----------------------------

# 1️⃣ Read CSV
df = pd.read_excel(CSV_FILE,'stmt')

# 2️⃣ Rename columns to simplify access
df.columns = [
    'SNo',       # Serial Number
    'ValDat',    # Value Date
    'TxnDat',    # Transaction Date
    'ChqNum',    # Cheque Number
    'Remarks',   # Transaction Remarks
    'WdrAmt',    # Withdrawal Amount
    'DepAmt',    # Deposit Amount
    'Bal'        # Balance
]

# 3️⃣ Clean & transform
def parse_date(d):
    return datetime.strptime(d.strip(), "%d-%m-%Y").date()

df['ValDat'] = df['ValDat'].apply(parse_date)
df['TxnDat'] = df['TxnDat'].apply(parse_date)

# Determine DC (Debit/Credit)
df['DC'] = df.apply(lambda x: 'D' if x['WdrAmt'] > 0 else 'C', axis=1)

# Determine Amount (max of withdrawal or deposit)
df['Amt'] = df.apply(lambda x: x['WdrAmt'] if x['WdrAmt'] > 0 else x['DepAmt'], axis=1)

# Create tdesc (transaction description)
df['tdesc'] = df['Remarks'].astype(str).str.strip()

# 4️⃣ Connect to MySQL
con=pc.getMSCon()
cursor = con.cursor()

# 5️⃣ Insert with duplicate check
for _, row in df.iterrows():
    vdate = row['ValDat']
    tdate = row['TxnDat']
    tdesc = row['tdesc']
    dc = row['DC']
    amt = row['Amt']
    remark = None
    edate = None
    tline = None

    # Check if record exists
    cursor.execute("""
        SELECT COUNT(*) FROM rcmain..tblbank
        WHERE vdate=%s AND tdate=%s AND tdesc=%s AND dc=%s AND amt=%s
    """, (vdate, tdate, tdesc, dc, amt))
    exists = cursor.fetchone()[0]

    if exists == 0:
        cursor.execute("""
            INSERT INTO rcmain..tblbank (vdate, tdate, tdesc, dc, amt, remark, edate, tline)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """, (vdate, tdate, tdesc, dc, amt, remark, edate, tline))
        print(f"Inserted: {tdesc} ({amt} {dc})")
    else:
        print(f"Skipped duplicate: {tdesc} ({amt} {dc})")

# 6️⃣ Commit and close
con.commit()
cursor.close()
con.close()

print("✅ Done inserting into tblbank.")
