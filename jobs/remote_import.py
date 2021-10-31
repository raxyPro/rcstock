
import pandas as pd
import pymysql
import sys
from sqlalchemy import create_engine
def import_table_remote(csvflname,tblname):
    db = 'rcprhkdi_rcpro'
    sqlEngine       = create_engine('mysql+pymysql://rcprhkdi_rax:HostingSQL00$@127.0.0.1:3306/rcprhkdi_rcpro', pool_recycle=3600)
    dbConnection    = sqlEngine.connect()    
    print("Connection Successfull")
    
    dbConnection.execute(f"DELETE FROM {tblname}")
    print(f"{tblname} Successfully Cleaned")
    df = pd.read_csv (csvflname)
    #print(df)
    #cols = "`,`".join([str(i) for i in df.columns.tolist()])
    #row=df.loc[0]
    #print(row)
    #sql = "INSERT INTO `book_details` (`" +cols + "`) VALUES (" + "%s,"*(len(row)-1) + "%s)"
    #print(sql)
    #mydb = pConf.getMSCon()
    #con = mydb.cursor()  
    #con.execute(sql, tuple(row))
    #exit(1)
    try:
        df1 = df.to_sql(tblname, dbConnection, if_exists='append',index = False,schema='rcprhkdi_rcpro')
        df = pd.read_sql(f"select * from {tblname}", dbConnection)        
        index = df.index
        number_of_rows = len(index)
        print(number_of_rows ," imported successfull")
        
    except ValueError as vx:
        print(vx)
    except Exception as ex:   
        print(ex)
    else:
        print("Table %s created successfully."%tblname);   
    finally:
        dbConnection.close()    
#print(__name__)
def Connect2Remote():
    from paramiko import SSHClient,AutoAddPolicy
    client = SSHClient()
    print("connecting SSH")
    try:
        client.set_missing_host_key_policy(AutoAddPolicy())
        client.connect('server270.web-hosting.com', port=21098,username='rcprhkdi', password='HostingMain00$')
        print("connection successfull")
        client.close()
        print("closing connect")
    except Exception as e:
        print(str(e))

if __name__=="__main__":
    import_table_remote('tblportfolio.csv', "tblportfolio")
    import_table_remote('tbltradebook.csv', "tbltradebook")
    import_table_remote('tblstockmaster.csv', "tblstockmaster")
    import_table_remote('tblalertmaster.csv', "tblalertmaster")

if __name__=="__main__1":
    #l=sys.path
    #for p in l:
    #    print(p)
    #Connect2Remote()
    from paramiko import SSHClient,AutoAddPolicy
    client = SSHClient()
    print("connecting SSH")
    try:
        client.set_missing_host_key_policy(AutoAddPolicy())
        client.connect('server270.web-hosting.com', port=21098,username='rcprhkdi', password='HostingMain00$')
        print("connection successfull")
        import_table_remote('tblportfolio.csv', "tblportfolio")
        import_table_remote('tbltradebook.csv', "tbltradebook")
        client.close()
        print("closing connect")
    except Exception as e:
        print(str(e))



    #exit(1)
