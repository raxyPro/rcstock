#updating data from local to remote
#https://towardsdatascience.com/how-to-read-csv-file-using-pandas-ab1f5e7e7b58
#https://pythontic.com/pandas/serialization/mysql
import sys

if (len(sys.argv)==1):
    print("No Argument Found")
    exit(0)

arg=sys.argv[1]
if (arg=="PF"):
    print("you want to action on ",arg)
    print("Updating PF Data on Remote Server")

#pip install sqlalchemy

from sqlalchemy import create_engine
import pymysql
import pandas as pd

def table_2_file():
    sqlEngine       = create_engine('mysql+pymysql://root:@127.0.0.1', pool_recycle=3600)
    dbConnection    = sqlEngine.connect()
    df           = pd.read_sql("select * from rcpro.tbltradebook", dbConnection)
    df.to_csv(r'tbltradebook.csv', index = False)
    pd.set_option('display.expand_frame_repr', False)
    print(df)
    dbConnection.close()

def file_2_table():
    
    sqlEngine       = create_engine('mysql+pymysql://root:@127.0.0.1/rcpro', pool_recycle=3600)
    dbConnection    = sqlEngine.connect()    
    
    tableName   = "tbl_trade_test"
    dbConnection.execute("DELETE FROM ",tableName)
    df = pd.read_csv ('tbltradebook.csv')
    #print(df)
    try:
        df1 = df.to_sql(tableName, dbConnection, if_exists='append')
    except ValueError as vx:
        print(vx)
    except Exception as ex:   
        print(ex)
    else:
        print("Table %s created successfully."%tableName);   
    finally:
        dbConnection.close()    


file_2_table()


