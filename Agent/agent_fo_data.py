#-- this is market analysis
import os,time,pandas as pd,io,sqlite3
import agent_config as ac
from datetime import date
import srv_db_sql as sdb
tdt, pdt = ac.getTradeDates()
today = date.today()
print("Today:", today, "Trade Date:", tdt, "Prev Trade Date:", pdt)


conn_fo=sdb.getConn('nse_fo.db')
cursor=conn_fo.cursor()
col=sdb.getColumns(conn_fo,"nsefo")
print(col)
def ShowBasicInfo():
    df=pd.read_sql_query(f"SELECT count(*) FROM nsefo", conn_fo)
    print(df)
    exit(1)
#ShowBasicInfo()


#Get Only Nifty Data 
def getNifty_csv():
    df=pd.read_sql_query(f"SELECT * FROM nsefo where sym='NIFTY'", conn_fo)
    if df.empty:
        print("No data in nsefo table")
    else:
        print(df.columns)
    df.to_csv(ac.temp_dir+"nse_fo.csv", index=False)
    conn_fo.close()
    print("nifty data prepared successfully " , len(df) , "raw imported" )
    exit(1)

#getNifty_csv()

def getNiftyTable():
    #cols = ['dt', 'sym', 'expdt', 'typ', 'stk', 'opn', 'hgh', 'low', 'cls', 'lst', 'pclose', 'cash', 'tqty', 'tval', 'ts', 'trd']
    
    cursor.execute("drop table nifty ")
    # create nifty table only if it doesn't already exist
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='nifty';")
    if cursor.fetchone() is None:
        cursor.execute("CREATE TABLE nifty AS SELECT * FROM nsefo WHERE sym='NIFTY';")
        conn_fo.commit()
        cnt = cursor.execute("SELECT COUNT(*) FROM nifty;").fetchone()[0]
        print(f"Created table 'nifty' with {cnt} rows")
    else:
        cnt = cursor.execute("SELECT COUNT(*) FROM nifty;").fetchone()[0]
        print(f"Table 'nifty' already exists with {cnt} rows")

    # ensure index exists for efficient queries on (sym, dt, expdt, stk)
    idx_name = "idx_nifty_sym_dt_exp_stk"
    cursor.execute("SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='nifty' AND name=?;", (idx_name,))
    if cursor.fetchone() is None:
        cursor.execute(f"CREATE INDEX {idx_name} ON nifty(sym, dt, expdt, stk);")
        conn_fo.commit()
        print(f"Created index '{idx_name}' on nifty(sym, dt, expdt, stk)")



def calcNiftyTable():
    lot = 75
    cursor = conn_fo.cursor()

    # -----------------------------
    # helper: check if column exists
    # -----------------------------
    def column_exists(table, column):
        cursor.execute(f"PRAGMA table_info({table});")
        return column in [row[1] for row in cursor.fetchall()]

    # -----------------------------
    # prem
    # -----------------------------
    if not column_exists("nifty", "prem"):
        cursor.execute("ALTER TABLE nifty ADD COLUMN prem REAL;")
        print("Added column: prem")

    cursor.execute("""
        UPDATE nifty
        SET prem = lst * ?;
    """, (lot,))
    print("Updated prem")

    # -----------------------------
    # d_to_e
    # -----------------------------
    if not column_exists("nifty", "d_to_e"):
        cursor.execute("ALTER TABLE nifty ADD COLUMN d_to_e INTEGER;")
        print("Added column: d_to_e")

    cursor.execute("""
        UPDATE nifty
        SET d_to_e = CAST(
            julianday(expdt) - julianday(dt)
            AS INTEGER
        );
    """)
    print("Updated d_to_e")

    # -----------------------------
    # ppd = premium per day
    # -----------------------------
    if not column_exists("nifty", "ppd"):
        cursor.execute("ALTER TABLE nifty ADD COLUMN ppd REAL;")
        print("Added column: ppd")

    cursor.execute("""
        UPDATE nifty
        SET ppd = CASE
            WHEN d_to_e > 0 THEN prem * 1.0 / d_to_e
            ELSE NULL
        END;
    """)
    print("Updated ppd")

    conn_fo.commit()

def verify_nifty_days_missing():
    """
    Verify NIFTY data exists for every trading day from 2025-08-01 to today's trading day.
    Uses trading calendar from agent_config (ac.getTradnigRange()).

    Prints missing dates and returns them as a list of strings (YYYY-MM-DD).
    """
    cur = conn_fo.cursor()

    # 1) expected trading days from ac (already filters weekends/holidays)
    tdays = ac.getTradnigRange()   # list[date] from 2025-01-01 to today (datetime.now().date())
    first_available = date(2025, 8, 1)
    tdays = [d for d in tdays if d >= first_available]
    if not tdays:
        print("No trading days returned by ac.getTradnigRange()")
        return []

    # 2) fetch distinct dates available in nifty table
    # dt format in DB could be 'YYYY-MM-DD' or similar; normalize via date() in sqlite
    rows = cur.execute("""
        SELECT DISTINCT date(dt) as d
        FROM nifty
        ORDER BY d;
    """).fetchall()

    present = set()
    for r in rows:
        if r and r[0]:
            present.add(r[0])  # 'YYYY-MM-DD'

    # 3) compare
    missing = []
    for d in tdays:
        ds = d.strftime("%Y-%m-%d")
        if ds not in present:
            missing.append(ds)

    # 4) print report
    if not missing:
        print(f"OK: nifty has data for all trading days from {tdays[0]} to {tdays[-1]}")
    else:
        print(f"Missing nifty days: {len(missing)}")
        # show last 30 missing (or all if less)
        print("Last missing dates:", missing[-30:])

    return missing


# call it at end


getNiftyTable()
calcNiftyTable()
missing_days = verify_nifty_days_missing()
print("Missing NIFTY days:", missing_days)
