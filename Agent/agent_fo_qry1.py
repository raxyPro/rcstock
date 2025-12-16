#-- this is market analysis
import agent_config as ac
import srv_db_sql as sdb
import pandas as pd


pd.set_option('display.max_columns', None)   # show all columns
pd.set_option('display.width', None)         # auto-detect width
pd.set_option('display.max_colwidth', None)  # do not truncate text
pd.set_option('display.max_rows', None)

conn = sdb.getConn('nse_fo.db')
cursor=conn.cursor()
print("Connected to database nse_fo.db")


#Simple Query

convert_to_query_this_prompt = "show 26000 ce 30-dec-25 lst order by dt"

q = """
SELECT
    dt,
    sym,
    expdt,
    typ,
    stk,
    cash,
    0 as time_value,
    d_to_e,
    ROUND(lst, 2) AS lst
FROM nifty
WHERE sym = 'NIFTY'
  AND stk = 26000
  AND typ = 'CE'
  AND expdt = '2025-10-28'
ORDER BY dt;
"""
df = pd.read_sql_query(q, conn)
df['time_value'] = (df['stk'] - df['cash']).round(2)
df['cash_chg'] = df['cash'].diff().round(2)
df['lst_chg']  = df['lst'].diff().round(2)
print(df)

exit(1)
#Simple Query

dt = '2025-12-12'
expdt='2025-12-30'
stk = 26000
typ='CE'
q = (
    "select dt,sym,expdt,typ,stk,lst,cash,d_to_e,prem,ppd "
    f"from nifty where sym='NIFTY' and dt='{dt}'"
    #f"  and expdt='{expdt}' "
    f"and (stk={stk} and typ='{typ}')  "
)
print(q)
df = pd.read_sql_query(q, conn)
df['dt'] = pd.to_datetime(df['dt']).dt.date
df['expdt'] = pd.to_datetime(df['expdt']).dt.date
cols_to_round = df.columns.difference(['stk'])
df[cols_to_round] = df[cols_to_round].round(2)
# show all dataframe columns when printing
df = df.sort_values(by='expdt')
print(df)



exit(1)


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
