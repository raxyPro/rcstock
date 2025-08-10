#https://www.sqlitetutorial.net/sqlite-python/creating-database/
#https://stackoverflow.com/questions/34672581/how-to-transform-a-huge-csv-into-sqlite-using-pandas

#Program to nseFO data to MySQL

#import raxsqllite as rsl
import sys
import conf_nse as nc
import os
import pandas as pd
import pystock_conf as pConf
from sqlalchemy import create_engine

def updateNSEData(tp,nseFile):
    #cmFile=r"C:\Users\Rampal\OneDrive\StockData\2021-Aug\cmDailyDef.csv"
    tblname = ""
    drop_col="" #additional column is created because the file has , in the end
    if tp=="Cash":
        drop_col='Unnamed: 13'
        tblname="tblnsecm"
    if tp=="FO":
        drop_col = 'Unnamed: 15'
        tblname="tblnsefo"

    print("Processing file " + nseFile)

    try:

        sql_c=f"select count(*) as Tot from {tblname} where timestamp='" + nc.DATE_GETD +"'"
        res,dc=pConf.getData(sql_c)
        #print(sql_c)
        t=int(dc[0]['Tot'])

        if t > 2000 :
            print(f"{tp} Data already Exists for ",cmFile)
        else :
            dbConnection = pConf.GetSQALCCon("Local")
            print(dbConnection)
            #df = pd.read_csv(cmFile)
            df = pd.read_csv(nseFile)
            df.drop([drop_col], axis=1,inplace=True)
            print(df.columns)
            #exit(1)
            df1 = df.to_sql(tblname, dbConnection, if_exists='append', index=False, schema='rcpro')
            res,dc=pConf.getData(sql_c)
            print(sql_c)
            t=int(dc[0]['Tot'])
            print(t, "Rows Appended in ",tblname)
    except Exception as e:
        print(str(e))

def updateFOLot():
    con=pConf.getMSCon()
    print("hi")
    p=nc.NSE_DATA_PATH
    df = pd.read_csv(p+'folot.csv')
    #df.to_sql('lots',conn,if_exists='append')
    #print("lots Data Appended")
    #print(df.head(200))
    print("Updating stock Master")
    sql = "update tblstockmaster set fostock='N',lot=0"
    if pConf.exeSQLCon(sql,con) == False:
        print("Error Executing SQL", sql )
        exit(1)

    for i in range(len(df)):
        rw = df.loc[df.index[i]]
        sym=rw[1]
        lot=rw[2]
        #print(sym,lot)
        sql =f"update tblstockmaster set fostock='Y', lot={lot} where nsecode='{sym}'"
        if pConf.exeSQLCon(sql,con) == False:
            print("Error Executing SQL", sym,lot )
            #exit(1)
        else:
            print("Succesfull Update", sym,lot )



if __name__ == "__main__":
    cmFile = nc.NSE_DATA_PATH + 'cm' + nc.DATE_GETD.replace('-', '') + 'bhav.csv'
    foFile = nc.NSE_DATA_PATH + 'fo' + nc.DATE_GETD.replace('-', '') + 'bhav.csv'
    #updateFOLot()
    updateNSEData("Cash",cmFile)
    updateNSEData("FO", foFile)

