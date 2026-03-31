
import pandas as pd
import numpy as np
from datetime import datetime
import srv_mysql as sdata

#tdt,cexp,nexp  = '2026-03-20','2026-03-30','2026-04-28'
tdt,cexp,nexp  = '2025-12-24','2025-12-30','2026-01-27'    



cn = sdata.getEngine()

query = f"""
    SELECT sym, stk, lot, opt, cls, expdt, dt, cash, oi
    FROM tblfo
    WHERE opt IN ('CE', 'PE') 
    AND dt  = '{tdt}'
    AND expdt IN ('{cexp}', '{nexp}')
"""
#df = pd.read_sql(query, cn)
#df.to_csv('temp.csv')

df=pd.read_csv('temp.csv')
#print(df.info())
df['expdt'] = pd.to_datetime(df['expdt'])

df_call_n=df.query(f'opt=="CE" and expdt=="{cexp}" and stk>cash').sort_values('stk').copy()
grp=['sym','expdt','opt']
print(df_call_n.groupby(grp).first())

df_call_f=df.query(f'opt=="CE" and expdt=="{nexp}" and stk>cash').sort_values('stk').copy()
grp=['sym','expdt','opt']
print(df_call_f.groupby(grp).first())
