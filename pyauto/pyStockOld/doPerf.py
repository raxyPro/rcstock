#https://www.dataquest.io/blog/python-pandas-databases/

import conf_nse as nc
import doPerfSQL as sq
import doPerfProc as fl
import sys
import os

import sqlite3
from sqlite3 import Error
import datetime


x=datetime.datetime.now()
print('Performance for ', nc.DATE_PERF )

s='RELIANCE'
if (len(sys.argv)>1):
    s=sys.argv[1]


sql_main="""
select timestamp,symbol,lot,option_typ as TYP,strike_pr,open,close,copn,ccls,(open_int/lot) as OI_LOT,premo,premc,
(premc-premo) as PRM_Gain
from foDaily 
"""
sql_cond="""
where 
option_typ='TYP_' and open>0 and close>0 and OI_LOT>50 and
STK_COND and
timestamp='DATE_PERF' and expiry_dt='EXP_DT'
order by PRM_Gain desc
"""
#and symbol='SYM_'


sql=sql_main+sql_cond

sql=sql.replace('DATE_PERF',nc.DATE_PERF)
sql=sql.replace('EXP_DT',nc.EXP_DT)
sql=sql.replace('SYM_',s)
sql=sql.replace('TYP_','CE')
sql=sql.replace('STK_COND','strike_pr>(copn+(copn*.05))')

print(sql)

fl.nseFO(nc.conn,sql)

sql=sql_main+sql_cond

sql=sql.replace('DATE_PERF',nc.DATE_PERF)
sql=sql.replace('EXP_DT',nc.EXP_DT)
sql=sql.replace('SYM_',s)
sql=sql.replace('TYP_','PE')

sql=sql.replace('STK_COND','strike_pr<(copn-(copn*.05))') 

fl.nseFO(nc.conn,sql)