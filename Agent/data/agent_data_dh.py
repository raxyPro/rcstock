#agent_dhan_ld.py = agent dhan live data
import sys
from datetime import datetime
import srv_ic_trade as st
import srv_config as ac 
import os, pandas as pd

sys.path.insert(0, os.path.join(ac.libs_path, "dhan"))

import srv_dhan as dh

temp_dir = ac.temp_dir + "\\dhan"
t0 = datetime.now()

print("Saving Trade Books to CSV..........",datetime.now())

dhan1 = dh.DhanTradeAPI()
dd=dhan1.get_all_trades("2026-04-01","2026-05-31",0)
#print(dd)
df=dhan1.dict2df(dd)
print(df.head())
df.to_csv(temp_dir+"\\dhan_trades.csv",index=False)


