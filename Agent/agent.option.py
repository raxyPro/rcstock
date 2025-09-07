import os

dt="2025-09-05"
t_dir=".//temp//"

if os.path.exists(t_dir)==False:
    os.makedirs(t_dir)

import pandas as pd,srv_db as sdb

fl="fo_exp_{dt}.csv".format(dt=dt.replace("-",""))
if os.path.exists(t_dir+fl):
    expdf=pd.read_csv(t_dir+fl)
    
else:
    res,expdf=sdb.getDF(f"select distinct sym,expdt from tblfo where dt='{dt}' ")
    expdf.to_csv(t_dir + fl, index=False)
#print(expdf.head(5))

fl="nifty_{dt}.csv".format(dt=dt.replace("-",""))
if os.path.exists(t_dir+fl):
    niftydf=pd.read_csv(t_dir+fl)
    
else:
    res,niftydf=sdb.getDF(f"select *  from tblfo where sym='NIFTY' and dt='{dt}' ")
    niftydf.to_csv(t_dir + fl, index=False)
#print(niftydf.head(5))
print("Current Nifty Price is ",niftydf.iloc[0]['cash'])

sql="select sym,"