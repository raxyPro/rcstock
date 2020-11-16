#https://www.sqlitetutorial.net/sqlite-python/creating-database/
#https://stackoverflow.com/questions/34672581/how-to-transform-a-huge-csv-into-sqlite-using-pandas

#Program to download the NseFO Bhav and Cash Bhav and save them to a folder
#import urllib2

#https://learndatasci.com/tutorials/python-finance-part-yahoo-finance-api-pandas-matplotlib/
import raxsqllite as rsl
import sys
import nseConf as nc
import os
import pandas as pd

import sqlite3
from sqlite3 import Error

def create_connection(db_file):
    """ create a database connection to a SQLite database """
    conn = None
    try:
        conn = sqlite3.connect(db_file)
        print(" DB Open Succecssfully SQLLite Version is " + sqlite3.version)
    except Error as e:
        print(e)
    finally:
        if conn:
            conn.close()

if (len(sys.argv)>1):
    nc.DATE_GETD=sys.argv[1]

cmDate=nc.NSE_DATA_PATH+'cm'+nc.DATE_GETD.replace('-','')+'bhav.csv'
foDate=nc.NSE_DATA_PATH+'fo'+nc.DATE_GETD.replace('-','')+'bhav.csv'




fo=True
cm=True
lot=False

db_file=r"C:\Users\ramsc\Dropbox\Code\pyData\raxData.db"
conn = sqlite3.connect(db_file)

#create_connection(r"C:\Users\ramsc\Dropbox\Code\pyData\raxData.db")
if cm:
    print("Processing file " + cmDate)
    try:
        rows=rsl.getrows(conn,"select count(*) from cmDaily where timestamp='" + nc.DATE_GETD +"'")
        c=int(rows[0][0])
        if (c>1000):
            print("Cash Data already Exists")
        else:
            df = pd.read_csv(cmDate)
            df.to_sql('cmDaily',conn,if_exists='append')
            print("Data Appended")
    except Error as e:
        print(str(e))
if fo:
    print("Processing file " + foDate)
    try:
        rows=rsl.getrows(conn,"select count(*) from foDaily where timestamp='" + nc.DATE_GETD +"'")
        f=int(rows[0][0])
        if (f>1000):
            print("FO Data already Exists")
        else:
            df = pd.read_csv(foDate)
            df.to_sql('foDaily',conn,if_exists='append')
            print("fo Data Appended")
    except Error as e:
        print(str(e))

if lot:
    df = pd.read_csv('mktlot.csv')
    df.to_sql('lots',conn,if_exists='append')
    print("lots Data Appended")

