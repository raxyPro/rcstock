#-- this is market analysis
import os,time

import agent_config as ac
from datetime import date

cfg = ac.get_config()
master_data = cfg['datafiles'] + "\\master\\"
dhan_data = cfg['datafiles'] + "\\dhan\\"

tdt, pdt = ac.getTradeDates()


today = date.today()
print("Today:", today, "Trade Date:", tdt, "Prev Trade Date:", pdt)

import srv_db as sdb
import pandas as pd
res,df= sdb.getDF("select * from tblcm where dt='"+str(tdt.date())+"' and ss='EQ'")

columns =['id', 'dt', 'sym', 'ss', 'opn', 'hgh', 'low', 'cls', 'lst', 'pcls','stlcls', 'tvol', 'tval', 'notrn']
df.columns = columns

# Calculate percentage gain
df['cls'] = df['cls'].astype(float)
df['pcls'] = df['pcls'].astype(float)
df['gain_pct'] = ((df['cls'] - df['pcls']) / df['pcls']) * 100
df['gain_pct'] = df['gain_pct'].round(2)

# Print top 20 gainers
top_gainers = df.sort_values(by='gain_pct', ascending=False).head(20)
print("Top Gainers:")
print(top_gainers[['sym', 'pcls', 'cls', 'gain_pct']])
