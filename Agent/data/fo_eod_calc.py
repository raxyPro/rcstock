import srv_mysql as aq
conn=aq.getConn()
sql="""
INSERT IGNORE INTO tbl_fo_dates (sym, expdt, dt)
SELECT DISTINCT
  sym,
  expdt,
  dt
FROM tblfo
WHERE sym IS NOT NULL
  AND expdt IS NOT NULL
  AND dt IS NOT NULL;
"""
conn._execute_query(sql)
conn.commit()
print("Inserted data into tbl_fo_dates")
import pandas as pd
df=pd.read_sql("SELECT * FROM tbl_fo_dates", conn)
print(df.head())