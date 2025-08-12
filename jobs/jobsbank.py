import pandas as pd
from datetime import datetime
from mysql.connector import IntegrityError
import mysql.connector

def get_mysql_connection(host="localhost", user="rax", password="900", database="rcmain", port=3306):
    """Return a MySQL connection object."""
    return mysql.connector.connect(
        host='localhost',
        user='rax',
        password='512',
        database='rcmain',
        port=3306
    )


def parse_date(d):
    """Convert DD-MM-YYYY string to date."""
    return datetime.strptime(d.strip(), "%d-%m-%Y").date()

def basic_eda(df):
    """Perform a quick EDA on the bank statement DataFrame."""
    print("\n📊 --- BASIC EDA ---")
    print(f"Rows: {df.shape[0]}, Columns: {df.shape[1]}")
    print("\nColumns & Missing Values:")
    print(df.isna().sum())

    print("\nDate Range (ValDat):", df['ValDat'].min(), "→", df['ValDat'].max())
    print("Date Range (TxnDat):", df['TxnDat'].min(), "→", df['TxnDat'].max())

    print("\nSummary Stats for Amounts:")
    print(df[['WdrAmt', 'DepAmt', 'Bal']].describe())

    print("\nTop 10 Descriptions:")
    print(df['Remarks'].value_counts().head(10))
    print("📊 --- END EDA ---\n")

def import_icici_bank(ac, filename):
    """Import ICICI bank statement into tblbank."""
    
    # 1️⃣ Read Excel
    df = pd.read_excel(filename, 'stmt')

    # 2️⃣ Rename columns
    df.columns = [
        'SNo', 'ValDat', 'TxnDat', 'ChqNum', 'Remarks',
        'WdrAmt', 'DepAmt', 'Bal'
    ]
    basic_eda(df)
    #exit(1)
    # 3️⃣ Transform dates & amounts
    df['ValDat'] = df['ValDat'].apply(parse_date)
    df['TxnDat'] = df['TxnDat'].apply(parse_date)
    df['DC'] = df.apply(lambda x: 'D' if x['WdrAmt'] > 0 else 'C', axis=1)
    df['Amt'] = df.apply(lambda x: x['WdrAmt'] if x['WdrAmt'] > 0 else x['DepAmt'], axis=1)
    df['tdesc'] = df['Remarks'].astype(str).str.strip()

    # 4️⃣ DB connection
    con = get_mysql_connection()
    cursor = con.cursor()

    inserted_count = 0
    skipped_count = 0

    for _, row in df.iterrows():
        vdate = row['ValDat']
        tdate = row['TxnDat']
        tdesc = row['tdesc']
        dc = row['DC']
        amt = row['Amt']
        remark = None
        edate = None
        txnline = None

        # Duplicate check
        cursor.execute("""
            SELECT COUNT(*) FROM tblbank
            WHERE ac=%s AND vdate=%s AND tdate=%s AND tdesc=%s AND dc=%s AND amt=%s
        """, (ac, vdate, tdate, tdesc, dc, amt))
        exists = cursor.fetchone()[0]

        try:
            if exists == 0:
                cursor.execute("""
                    INSERT INTO tblbank (ac, vdate, tdate, tdesc, dc, amt, remark, edate, txnline)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (ac, vdate, tdate, tdesc, dc, amt, remark, edate, txnline))
                inserted_count += 1
                print(f"Inserted: {tdesc} ({amt} {dc})")
            else:
                skipped_count += 1
                print(f"Serious duplicate: {tdesc} ({amt} {dc})")
        except IntegrityError:
            skipped_count += 1
            #print(f"Skipped duplicate (DB catch): {tdesc} ({amt} {dc})")
            pass

    con.commit()
    cursor.close()
    con.close()

    print(f"✅ Done importing {ac}. Inserted: {inserted_count}, Skipped: {skipped_count}")

def import_sbi_card(filename):
    """
    Import SBI card statement into tblbank.
    Expected columns: ac, Date, Description, DC, Amt
    Example row:
    sbi5208	26/07/2025	INNOVATIVE RETAIL CONC Bangalore IN	Debit	1,358.39
    """
    import pandas as pd

    # Read file (Excel or CSV)
    if filename.lower().endswith('.xls') or filename.lower().endswith('.xlsx'):
        df = pd.read_excel(filename)
    else:
        df = pd.read_csv(filename, sep=None, engine='python')

    # Clean columns
    df.columns = [c.strip().lower() for c in df.columns]
    print(f"Columns found: {df.columns.tolist()}")
    required_cols = {'ac', 'date', 'description', 'dc', 'amt'}
    if not required_cols.issubset(df.columns):
        raise ValueError(f"Input file must have columns: {required_cols}")

    print("\n📊 --- BASIC EDA ---")
    print(f"Rows: {df.shape[0]}, Columns: {df.shape[1]}")
    print("\nColumns & Missing Values:")
    print(df.isna().sum())

    
    #exit(1)

    # Prepare DB connection
    con = get_mysql_connection()
    cursor = con.cursor()
    inserted_count = 0
    skipped_count = 0

    for _, row in df.iterrows():
        ac = str(row['ac']).strip()
        # Date conversion: supports DD/MM/YYYY and YYYY-MM-DD
        date_str = str(row['date']).strip()
        vdate = None
        for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%Y-%m-%d %H:%M:%S"):
            try:
                vdate = datetime.strptime(date_str, fmt).date()
                break
            except Exception:
                continue
        if vdate is None:
            print(f"Date parse error: {row['date']}")
            continue

        tdate = vdate
        tdesc = str(row['description']).strip()
        dc_raw = str(row['dc']).strip().lower()
        dc = 'D' if dc_raw == 'debit' else ('C' if dc_raw == 'credit' else dc_raw[:1].upper())
        try:
            amt = float(str(row['amt']).replace(',', ''))
        except Exception as e:
            print(f"Amt parse error: {row['amt']} ({e})")
            continue

        remark = None
        edate = None
        txnline = None

        # Duplicate check
        cursor.execute("""
            SELECT COUNT(*) FROM tblbank
            WHERE ac=%s AND vdate=%s AND tdate=%s AND tdesc=%s AND dc=%s AND amt=%s
        """, (ac, vdate, tdate, tdesc, dc, amt))
        exists = cursor.fetchone()[0]

        try:
            if exists == 0:
                cursor.execute("""
                    INSERT INTO tblbank (ac, vdate, tdate, tdesc, dc, amt, remark, edate, txnline)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (ac, vdate, tdate, tdesc, dc, amt, remark, edate, txnline))
                inserted_count += 1
                print(f"Inserted: {ac} | {tdesc} ({amt} {dc})")
            else:
                skipped_count += 1
                print(f"Duplicate: {ac} | {tdesc} ({amt} {dc})")
        except IntegrityError:
            skipped_count += 1
            pass

    con.commit()
    cursor.close()
    con.close()
    print(f"✅ Done importing. Inserted: {inserted_count}, Skipped: {skipped_count}")

if __name__ == "__main__":
    icici_bank=0
    sbi_bank=1
    if icici_bank:
        ac = "ic73"
        filename = r"C:\Users\Hp\ramsc-od\OneDrive\fy2026\icicibank\ic73.xls"
        import_icici_bank(ac, filename)
    if sbi_bank:
        #filename = r"C:\Users\Hp\ramsc-od\OneDrive\fy2026\sbi\sbi0332.xls"
        filename = r"C:\Users\Hp\ramsc-od\OneDrive\fy2026\sbi\sbi5208.xls"
        import_sbi_card(filename)


