#-- this is market analysis
import agent_config as ac
import srv_db as sdb

import sqlite3
import pandas as pd
fo_file=ac.data_dir + "bhav\\" +  ac.pc + "\\nse_fo.db"

conn = sqlite3.connect(fo_file)
cursor = conn.cursor()
DEF = False
if DEF:
    #find out table name if you do not know
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = cursor.fetchall()
    for t in tables:
        print(t[0])
    #find out columns in a table if you do not know
    cursor.execute("PRAGMA table_info(" + t[0] + ");")
    columns = cursor.fetchall()
    print(columns)
    for c in columns:
        print(c[1], c[2])
    #now time for query

    # create/replace nifty table with all rows where sym='NIFTY'
#cursor.execute("DROP TABLE IF EXISTS nifty;")

# create nifty table only if it doesn't already exist
cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='nifty';")
if cursor.fetchone() is None:
    cursor.execute("CREATE TABLE nifty AS SELECT * FROM nsefo WHERE sym='NIFTY';")
    conn.commit()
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
    conn.commit()
    print(f"Created index '{idx_name}' on nifty(sym, dt, expdt, stk)")

# (optional) show query plan to verify the index will be used
dt1 = '2025-10-03'
dt2 = '2025-10-10'
expdt='2025-10-14'
stk_ce = 24850
stk_pe = 24800

q = (
    "select dt,sym,expdt,typ,stk,lst,cash "
    "from nifty where sym='NIFTY' and "
    f"(dt='{dt1}' or dt='{dt2}') and expdt='{expdt}' "
    f"and (stk={stk_ce} and typ='CE')  "
)

print(cursor.execute("EXPLAIN QUERY PLAN " + q).fetchall())
df = pd.read_sql_query(q, conn)
# show all dataframe columns when printing
pd.set_option('display.max_columns', None)
print(df)

q = (
    "select dt,sym,expdt,typ,stk,lst,cash "
    "from nifty where sym='NIFTY' and "
    f"(dt='{dt2}' or dt='{dt1}') and expdt='{expdt}' "
    f"and (stk={stk_pe} and typ='PE')  "
)

print(cursor.execute("EXPLAIN QUERY PLAN " + q).fetchall())
df = pd.read_sql_query(q, conn)
# show all dataframe columns when printing
pd.set_option('display.max_columns', None)
print(df)
