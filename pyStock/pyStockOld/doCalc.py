#https://www.sqlitetutorial.net/sqlite-python/creating-database/
#https://stackoverflow.com/questions/34672581/how-to-transform-a-huge-csv-into-sqlite-using-pandas

#Program to download the NseFO Bhav and Cash Bhav and save them to a folder
#import urllib2
#nseCalc.py - find out which FO Performed better today
#Date Reference https://www.sqlitetutorial.net/sqlite-python/creating-database/
#https://www.w3schools.com/python/ref_func_print.asp
#https://www.sqlitetutorial.net/sqlite-python/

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


