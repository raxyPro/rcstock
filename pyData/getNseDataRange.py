#get nsedata for range
#22-Aug-21 update - the nse URL Download does not work
import conf_nse as nc
import pandas as pd
import nseGetData as NGD
import time 

import datetime
import sqlite3
from sqlite3 import Error
import raxLibSQL as rsl

def getSaveCashData(d):
    print(a," This is Data Date")
    NGD.GetNSaveCashData(d)
    cmDate=nc.NSE_DATA_PATH+'cm'+d.replace('-','')+'bhav.csv'
    rows=rsl.getrows(nc.conn,"select count(*) from cmDaily where timestamp='" + d +"'")
    c=int(rows[0][0])
    if (c>1000):
        print("Cash Data already Exists " + cmDate)
    else:
        df = pd.read_csv(cmDate)
        df.to_sql('cmDaily',nc.conn,if_exists='append')
        print("Data Appended " + cmDate)
        time.sleep(2)

def getSaveFoData(d):
    #time.sleep(3)
    print(a," This is Data Date")
    NGD.GetNSaveFOData(d)
    foDate=nc.NSE_DATA_PATH+'fo'+d.replace('-','')+'bhav.csv'
    rows=rsl.getrows(nc.conn,"select count(*) from foDaily where timestamp='" + d +"'")
    c=int(rows[0][0])
    if (c>30000):
        print("FO Data already Exists " + foDate)
    else:
        print("FO Data Does Not Exists " + foDate)
        df = pd.read_csv(foDate)
        df.to_sql('foDaily',nc.conn,if_exists='append')
        print("Data Appended " + foDate)
        time.sleep(1)

#mem_con=sqlite3.connect(":memory:")
a = datetime.datetime(2019,10,1)
b = datetime.datetime.today()
print(a,b)
while (a < b):
    w=a.strftime('%A')
    d=a.strftime('%d-%b-%Y').upper()
    #print(d)
    #print(a,a.strftime('%A'))
    sql="select count(*) from nseHoliday where lower(date1)=lower('" + d + "')"
    #print(sql)
    row=rsl.getrows(nc.conn,sql)
    n=int(row[0][0])
    if (n>0):
        print(a, "Holiday")
    elif (w=='Saturday' or w=='Sunday'):
        print(a, "Weekend" )
    else:
        getSaveCashData(d)
        getSaveFoData(d)
          
    a=a + datetime.timedelta(days = 1)
    
'Wednesday'
    
#numdays = 100
#dateList = []
#for x in range (0, numdays):
#    dateList.append(a - datetime.timedelta(days = x))
#print (dateList)