import srv_db_sql as sdb
import pandas as pd

nse_conn = sdb.getConn('nse_cash.db')
print("NSE DB connected")
tbl=sdb.getTables(nse_conn)
nse_cur=nse_conn.cursor()
print(tbl)
col=sdb.getColumns(nse_conn,"filesmaster")
print(col)
nse_cur.execute('delete from filesmaster where ftype="fo" and fname="BhavCopy_NSE_FO_0_0_0_20251217_F_0000.csv.zip"')
nse_conn.commit()

df=pd.read_sql_query("SELECT * from filesmaster WHERE ftype='fo' and fname='BhavCopy_NSE_FO_0_0_0_20251217_F_0000.csv.zip'", nse_conn)
print(df.tail())
print("NSE DB Closed")



fo_conn = sdb.getConn('nse_fo.db')
tbl=sdb.getTables(fo_conn)
print("FO DB connected")

print(tbl)
df=pd.read_sql_query("SELECT * from nsefo limit 1", fo_conn)
print(df)
fo_cur=fo_conn.cursor()
print("Count of records in nsefo for dt=2025-12-17")
df=pd.read_sql_query("SELECT count(*) from nsefo WHERE dt='2025-12-17'", fo_conn)
print(df)

fo_cur.close()
fo_conn.close()
print("FO DB Closed")