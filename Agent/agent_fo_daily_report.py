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

nifty_today={'open':25930.05,'high':26047.15,'low':25834.35,'close':25860.10}
#nifty performacne today

expdt=['2025-12-23','2025-12-30','2026-01-27','2026-02-24','2026-03-31']
df = pd.read_sql_query("SELECT dt,sym,expdt,typ,stk,opn,cls,cash,d_to_e,prem,ppd from nifty WHERE stk=26000 and dt='2025-12-16' and expdt='2025-12-30'", conn)
print(df)