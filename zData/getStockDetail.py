#@21-Oct-21 - This can be modified and used
#https://www.dataquest.io/blog/python-pandas-databases/
#Get All the Details of the stock
#22-Aug-21 -- not sure what this program does

import conf_nse as nc
import os
import sys
import sqlite3
from sqlite3 import Error
import datetime

import pandas as pd

s="RELIANCE"
if len(sys.argv)>1:
    s=sys.argv[1]

sql="select * from nseMaster where symbol='" + s + "'"
#cur=nc.conn.cursor()
#cur.execute(sql)
#rw=cur.fetchall()
df = pd.read_sql_query(sql, nc.conn)

if (len(df)==0):
    print(s + " Stock Details Not Found")
    exit(0)

print(df)
print("\n")

sql = "select substr(date,1,10),symbol,open,high,low,close from cmYahoo where symbol='" + s + "' order by bhavdate"

df = pd.read_sql_query(sql, nc.conn)

#df.insert(loc=2,column='Gain',value='')
df.insert(loc=len(df.columns),column='Gain',value='')
df['Gain'] = df['close'] - df['open']
df['GainP'] = ((df['close'] - df['open'])/df['open'])* 100
#df.assign(Gain=lambda x: x.open - x.close)


print(df.tail(5))

sql_fo_1="""

select timestamp,symbol,lot,option_typ as TYP,strike_pr,open,close,copn,ccls,(open_int/lot) as OI_LOT,premo,premc,
(premc-premo) as PRM_Gain

 from foDaily 
where 
option_typ='OT_' and open>0 and close>0 and OI_LOT>50 and
timestamp='DATE_PERF' and expiry_dt='EXP_DT'
and symbol='SYM_'

"""
sql_fo_1=sql_fo_1.replace('DATE_PERF',nc.DATE_PERF)
sql_fo_1=sql_fo_1.replace('EXP_DT',nc.EXP_DT)
sql_fo_1=sql_fo_1.replace('SYM_',s)
sql_fo_1=sql_fo_1.replace('OT_','CE')

df = pd.read_sql_query(sql_fo_1, nc.conn)

print("call performace")
print(df)

sql_fo_1=sql_fo_1.replace('CE','PE')

print("Put performace")
print(df)

#x=datetime.datetime.now()
#print('Performance for ', nc.DATE_PERF )
#fl.nseFO(nc.conn,sq.sql_fo_1)


