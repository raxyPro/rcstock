#updating data from local to remote
#https://towardsdatascience.com/how-to-read-csv-file-using-pandas-ab1f5e7e7b58
#https://pythontic.com/pandas/serialization/mysql
import sys


#pip install sqlalchemy

from sqlalchemy import create_engine
import pymysql
import pandas as pd
import pystock_conf as pConf

def export_table(tbname):
    sqlEngine       = create_engine('mysql+pymysql://root:@127.0.0.1:3406', pool_recycle=3600)
    dbConnection    = sqlEngine.connect()
    df           = pd.read_sql(f"select * from rcpro.{tbname}", dbConnection)
    f=f'{tbname}.csv'
    df.to_csv(f, index = False)
    #pd.set_option('display.expand_frame_repr', False)
    #print(df)
    dbConnection.close()
    print(f"table {tbname} exported successfully")


def copy_file_to_remote(flname,floc):
    #https://docs.python.org/3/library/ftplib.html
    #not sure how to upload file in this method
    from ftplib import FTP
    h="ftp.rcpro.in"
    u="admin@rampalchauhan.com"
    p='HostingFtp00$'
    try:
        ftp = FTP(h)
        ftp.login(user=u,passwd=p)
        #print(ftp.getwelcome())
        ftp.cwd(floc)
        #print(ftp.retrlines('LIST'))
        #fn=r"C:\Users\Rampal\Dropbox\AppDev\Projects\rcpro.in\config\dailytoken.txt"
        fn=flname
        file=open(fn,"rb")
        ftp.storlines(f'STOR {flname}',file)
        #print(ftp.retrlines('LIST'))
        #ftp.close()
        ftp.quit()
        print(f"{flname} copied success to {floc}......")
    except Exception as e:
        print("FTP error",str(e))



'''
if (len(sys.argv)==1):
    print("No Argument Found")
    exit(0)

arg=sys.argv[1]
if (arg=="PF"):
    print("you want to action on ",arg)
    print("Updating PF Data on Remote Server")
'''

export_table ('tblportfolio')
export_table ('tbltradebook')
export_table ('tblstockmaster')
export_table ('tblalertmaster')

copy_file_to_remote ('tblportfolio.csv','/datafiles')
copy_file_to_remote ('tbltradebook.csv','/datafiles')
copy_file_to_remote ('tblstockmaster.csv','/datafiles')
copy_file_to_remote ('tblalertmaster.csv','/datafiles')

#import_table_remote ('tblportfolio.csv',"tblportfolio_temp")
