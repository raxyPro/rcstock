#----------this is for doing calculation

import conf_nse as nc
import doCalcSQL as sq
import doCalcProc as fl

import os
#import pandas as pd

import sqlite3
from sqlite3 import Error
import datetime

mon=['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC']

print(mon)

x=datetime.datetime.now()
print('Calculating for ', nc.DATE_CALC )

print(len(sq.sql_add_col_fo))
for q in sq.sql_add_col_fo:
    fl.update_task(nc.conn,q,'NoParan')

print(sq.sql_update_fo1)

fl.update_task(nc.conn,sq.sql_update_fo1,'NoParan')

nc.conn.commit()


