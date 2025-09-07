import os
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
import sys,shutil,pandas as pd
import agent_config as ac
from datetime import datetime
import srv_db as sdb
import math

def importNseCashFile(p,f):
    
    # Establish a connection to the MySQL database
    mydb = sdb.getMSCon()  # Assumes sdb.getMSCon() establishes the connection
    con = mydb.cursor()

    # Load the CSV file into a DataFrame
    #p='C:\\Users\\Hp\\OneDrive\\nseZips\\2024'
    #f='BhavCopy_NSE_CM_0_0_0_20240528_F_0000'

    date_str = f.split('_')[6]
    date_obj = datetime.strptime(date_str, '%Y%m%d')
    file_date = date_obj.strftime('%Y-%m-%d')

    #print(file_date)


    #print(df.head())
    #exit()
    sql=f"select count(*) from tblfiles where fname='{f}'"
    res,df1=sdb.getDF(sql)
    if df1.iloc[0,0]>0:
        print(f"{f} File already imported")
        return
    else:
        print(f"{f} importing in database........the cash file")
    pf = p  + f
    df = pd.read_csv(pf, compression='zip')
    print(df.head())
    # Select all the rows and necessary columns from the DataFrame to insert into MySQL
    data_to_insert = df[['TradDt', 'TckrSymb', 'SctySrs','OpnPric', 'HghPric', 'LwPric', 
                        'ClsPric', 'LastPric', 'PrvsClsgPric',  'SttlmPric', 
                         'TtlTradgVol', 'TtlTrfVal', 'TtlNbOfTxsExctd']]

    # Step 3: Establish a MySQL connection and insert all rows from df
    try:

        # --- sanitize your DataFrame BEFORE building tuples ---
        # 1) Replace NaN with None (maps to SQL NULL)
        data_sanitized = data_to_insert.where(pd.notna(data_to_insert), None)

        # 2) Ensure native Python types (avoid numpy.int64, numpy.float64)
        #    to_numpy(object=True) gives Python objects instead of numpy scalars
        rows = [tuple(row) for row in data_sanitized.to_numpy(dtype=object)]

        sql_insert_query = """
        INSERT INTO tblcm
        (dt, sym, ss, opn, hgh, low, cls, lst, pcls, stlcls, tvol, tval, notrn)
        VALUES
        (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """

        # Use a dedicated cursor name (I'll assume `con` is your cursor)
        con.executemany(sql_insert_query, rows)
        mydb.commit()

        # Insert/Upsert into tblfiles
        dt = datetime.now().date()
        con.execute(
            """
            INSERT INTO tblfiles (fname, idate, recs)
            VALUES (%s, %s, %s)
            ON DUPLICATE KEY UPDATE recs = VALUES(recs), idate = VALUES(idate)
            """,
            (f, dt, len(rows))
        )
        mydb.commit()

        print(f"tblcm {len(rows)} record(s) inserted and tblfiles - {con.rowcount} row(s) affected")

    except Exception as e:
        print("Error while insert to MySQL:", e)

    finally:
        if mydb.is_connected():
            con.close()  # Close the cursor
            mydb.close()  # Close the connection
            #print("MySQL connection is closed")
    print(datetime.now())

import pandas as pd
import numpy as np
from datetime import datetime

def importNseOptionFile(p, f):
    """
    Import NSE option CSV (zipped) into MySQL tblfo,
    log file import in tblfiles.
    Handles NaN/NaT conversion → NULL (None) for cross-platform consistency.
    """

    # --- Connect to DB ---
    mydb = sdb.getMSCon()  # your function for connection
    con = mydb.cursor()

    # --- Parse file date ---
    date_str = f.split('_')[6]
    date_obj = datetime.strptime(date_str, '%Y%m%d')
    file_date = date_obj.strftime('%Y-%m-%d')

    # --- Check if file already imported ---
    sql=f"select count(*) from tblfiles where fname='{f}'"
    res,df1=sdb.getDF(sql)
    if df1.iloc[0,0]>0:
        print(f"{f} File already imported")
        return
    else:
        print(f"{f} importing in database........the option file")


    # --- Read CSV from zip ---
    pf = p + f
    df = pd.read_csv(pf, compression='zip')

    # --- Select relevant columns ---
    data_to_insert = df[['TradDt', 'TckrSymb', 'FinInstrmNm', 'NewBrdLotQty',
                         'XpryDt', 'StrkPric', 'OptnTp', 'OpnPric', 'HghPric',
                         'LwPric', 'ClsPric', 'LastPric', 'PrvsClsgPric',
                         'UndrlygPric', 'SttlmPric', 'OpnIntrst',
                         'ChngInOpnIntrst', 'TtlTradgVol', 'TtlTrfVal',
                         'TtlNbOfTxsExctd']]

    try:
        # --- Clean DataFrame ---
        data_sanitized = data_to_insert.where(pd.notna(data_to_insert), None)
        rows = [tuple(row) for row in data_sanitized.to_numpy(dtype=object)]


        # --- Insert into tblfo ---
        sql_insert_query = """
            INSERT INTO tblfo
            (dt, sym, cont, lot, expdt, stk, opt, opn, hgh, low,
             cls, lst, pcls, cash, stlcls, oi,
             chg_oi, tvol, tval, notrn)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s)
        """
        con.executemany(sql_insert_query, rows)
        mydb.commit()

        # --- Insert/update tblfiles ---
        dt = datetime.now().date()
        con.execute("""
            INSERT INTO tblfiles (fname, idate, recs)
            VALUES (%s, %s, %s)
            ON DUPLICATE KEY UPDATE recs=%s, idate=%s
            """,
            (f, dt, len(rows),
             len(rows), dt)
        )
        mydb.commit()

        print(f"tblfo: {len(rows)} record(s) inserted")
        print(f"tblfiles: {con.rowcount} row(s) affected")

    except Exception as e:
        print("❌ Error while inserting:", e)

    finally:
        if mydb.is_connected():
            con.close()
            mydb.close()
    print(datetime.now())

def doFOCalc():
    import pystock_conf as pc
    import os
    from datetime import datetime
    
    
    def focalc(lstDates):
        mydb = pc.getMSCon()
        con = mydb.cursor()    
        for dt in lstDates:
            mydb=pc.getMSCon()
            con=mydb.cursor()
            print("doing calculation for bhav date ",dt,"started at ",datetime.now())

            #con.execute(f"update tblfo set dis=0,oprem=0,cprem=0,pl=0 where expdt='{dt}';")
            con.execute(f"update tblfo set opt='XX', stk=0 where dt='{dt}' and opt is null ")
            print(f"Opt  updated successfully {con.rowcount}")

            sql=f"""
                update tblfo set dis=
                CASE
                    WHEN opt ="CE"  THEN ((stk-cash)/cash) * 100
                    WHEN opt ="PE"  THEN ((cash-stk)/cash) * 100
                    ELSE 0
                END,
                oprem = lot * opn,
                cprem = lot * cls,
                pl = cprem-oprem,
                calc='Y'
                where dt='{dt}' and (calc is null or calc='N');
            """

            print(sql)
            con.execute(sql)
            print(f"pre,pl,dis  updated successfully {con.rowcount}")
            print("doing calculation for bhav date ",dt,"ended at ",datetime.now())
            mydb.commit()

    def updateDates():
        sql="delete from tblfodates;"
        pc.exeSQL(sql)
        print("tblfodates update started",datetime.now())
        sql="""
        INSERT IGNORE INTO tblfodates (expdt, dt)
        SELECT DISTINCT expdt, dt
        FROM tblfo where sym='RELIANCE' #Only stock expiries are considered
        ORDER BY expdt, dt;"""
        pc.exeSQL(sql)
        print("tblfodates update completed",datetime.now())

    import pystock_conf as pc
    sql="select distinct dt from tblfo where calc is null or calc='N';"
    #sql="select distinct dt from tblfo where pl=1 or pl=100;"
    res,df=pc.getDF(sql)
    l=df['dt'].tolist()
    if len(l)==0:
        print("No data to calculate")
    else:
        l=[d.strftime('%Y-%m-%d') for d in l]
        for dt in l:
            focalc([dt])
    updateDates() 



def unZipNseFiles(directory_path):
    import os
    import zipfile
    import shutil
    #directory_path = 'C:\\Users\\Hp\\OneDrive\\nseZips\\2023\\'
    zip_folder = os.path.join(directory_path, 'zips')

    if not os.path.exists(zip_folder):
        os.makedirs(zip_folder)
    print(f"Processing {directory_path}")
    i=0
    for item in os.listdir(directory_path):
        if item.endswith('.zip'):
            i+=1
            file_path = os.path.join(directory_path, item)
            with zipfile.ZipFile(file_path, 'r') as zip_ref:
                zip_ref.extractall(directory_path)
            shutil.move(file_path, os.path.join(zip_folder, item))
    print(f"Processed {i} files {directory_path}")
    


def ProcessFOFiles():
    import pystock_conf as pc
    import os
    res,df=pc.getDF("select * from tblfiles")
    #get the files in directory into a list
    #print(df.head(10))
    lst_db=df['fname'].tolist()
    #print(lst_db[:10])
    
    directory_path = ac.get_config()['nsefiles']
    lst_os=os.listdir(directory_path)
    #print(lst_os[:10])
    for file in lst_os:
        if file not in lst_db:
            print(file)
            
            if file.startswith("BhavCopy_NSE_FO"):
                print("Importing FO")
                importNseOptionFile(directory_path, file)
                doFOCalc()
            if file.startswith("BhavCopy_NSE_CM"):
                print(file,"Importing CM")
                importNseCashFile(directory_path, file)


            #exit(1)
def sortfiles():
    
    directory_path = ac.get_config()['nsefiles']
    for filename in os.listdir(directory_path):
        if filename.startswith('BhavCopy_NSE') :
            parts = filename.split('_')
            if len(parts) > 6:
                date_str = parts[6]
                if len(date_str) == 8 and date_str.isdigit():
                    year = date_str[:4]
                    year_dir = os.path.join(directory_path, year)
                    if not os.path.exists(year_dir):
                        os.makedirs(year_dir)
                    src = os.path.join(directory_path, filename)
                    dst = os.path.join(year_dir, filename)
                    shutil.move(src, dst)
                    print(f"Moved {filename} to {year_dir}")

def processfiles():
    directory_path = ac.get_config()['nsefiles']
    for filename in os.listdir(directory_path):
        if filename.startswith('BhavCopy_NSE_CM'):
            importNseCashFile(directory_path, filename)
        if filename.startswith('BhavCopy_NSE_FO'):
            importNseOptionFile(directory_path, filename)
    #doFOCalc()

if __name__ == "__main__":
    processfiles()
    #sortfiles()
    #exit(1)
    #print(sys.argv)
    #if len(sys.argv)==1:
    #    print("No arguments passed")
    #    exit()  
    #act=sys.argv[1]
    #if act=="UZ":
        #Step 1 - download the option files from NSE
        #unZipNseFiles(directory_path = 'C:\\Users\\Hp\\OneDrive\\nseZips\\2024\\')        
    #if act=="FO":
    #    ProcessFOFiles()
    #if act=="YH":
        #step 2 - download the yahoo data
        #import srv_yahoo as yoh
        #yoh.getYahoo500Data()
    #pass



