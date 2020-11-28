#get icharts daily data and update into database
#
import requests
import pystock_conf as PYC
import csv
import copy
from datetime import datetime
import rcpro_config as RCF

import pandas as pd
from sqlalchemy import create_engine
import pymysql
import sys
import os

def iChartDataExists(dt,tot):
    #dt=datetime.now().strftime("%d-%m-%Y")

    sql = "SELECT count(*) as Tot FROM `tblichart_df`"
    sql += f"where TRIM(DATE_FORMAT(p_date, '%d-%m-%Y'))='{dt}'"
    res,ds = PYC.getData(sql)
    print(ds)
    t = ds[0]['Tot']
    if t==tot:
        return True
    else:
        return False

def downloadiChartFile(fl):
    url = "https://www.icharts.in/includes/screener/EODScan.php?export=1"
    response = requests.get(url)
    #print (response.headers)
    #print(response.content)
    f=open(fl,"w+")
    f.write(response.text)
    f.close()
    print("file successfully downloaded",fl)
    

def updateIChartData():
    dbConnection       =  PYC.GetSQCon('local')
    dt=datetime.now().strftime("%d-%b-%Y")
    dpath=PYC.getDataPath()
    fl=f"{dpath}ichart-{dt}.csv"
    df = pd.read_csv(fl) 
    tblname="tblichart_df"
    try:
        df = df.to_sql(tblname, dbConnection, if_exists='append',index = False,schema='rcpro')
        m=f"ichart data imported successfully {fl}"
        print(m)
        RCF.logEvent(m)
    except Exception as e:
        if "Duplicate" in e.args[0]:
            m="Data Already Exists"
            print(m)
        else:
            RCF.logException(e)
            print(e.args)
    finally:
        pass

def ProcessJob():
    #sql = "SELECT * FROM information_schema.tables WHERE table_schema = 'rcPro'  AND table_name = ''"
    try:
        print("Started ichart data download and update",datetime.now())
        dt=datetime.now().strftime("%d-%b-%Y")
        dpath=PYC.getDataPath()
        fl=f"{dpath}ichart-{dt}.csv"
        if os.path.exists(fl):
            print("file exists ", fl)
        else:
            downloadiChartFile(fl)
        df = pd.read_csv(fl) 
        #print(df.shape)
        dt=df['p_date'][0]
        total_rows = df['p_date'].count
        print (total_rows)        
        if iChartDataExists(dt) == True:
            print("Data Already Exists", fl)
        else:
            updateIChartData()
            print("Ended ",datetime.now())
    except Exception as e:
        print("error",str(e))

if __name__=="__main__":
    ProcessJob()
    #iChartDataExists()