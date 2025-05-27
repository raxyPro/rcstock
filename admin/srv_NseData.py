
def importNseCashFile(p,f):
    import pandas as pd
    from datetime import datetime
    import pystock_conf as pc
    
    # Establish a connection to the MySQL database
    mydb = pc.getMSCon()  # Assumes pc.getMSCon() establishes the connection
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
    res,df1=pc.getDF(sql)
    if df1.iloc[0,0]>0:
        print(f"{f} File already imported")
        return
    else:
        print(f"{f} importing in database........")
    pf = p  + f
    df = pd.read_csv(pf)
    # Select all the rows and necessary columns from the DataFrame to insert into MySQL
    data_to_insert = df[['TradDt', 'TckrSymb', 'SctySrs','OpnPric', 'HghPric', 'LwPric', 
                        'ClsPric', 'LastPric', 'PrvsClsgPric',  'SttlmPric', 
                         'TtlTradgVol', 'TtlTrfVal', 'TtlNbOfTxsExctd']]

    # Step 3: Establish a MySQL connection and insert all rows from df
    try:
        sql_insert_query = """
        INSERT INTO tblcm (dt, sym,ss, opn, hgh, low, cls, lst, pcls,stlcls, tvol, tval, notrn)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """


        # Create a list of tuples from the DataFrame (all rows)
        data_to_insert_tuples = [tuple(row) for row in data_to_insert.to_numpy()]

        # Execute the prepared statement with the list of tuples
        con.executemany(sql_insert_query, data_to_insert_tuples)
        mydb.commit()
        # Commit the changes to the database
        dt=datetime.now().date()
        #
        con.execute("INSERT INTO tblfiles (fname, idate, recs) VALUES (%s, %s, %s) ON DUPLICATE KEY UPDATE recs=%s,idate=%s", (f, dt, len(data_to_insert), len(data_to_insert),dt))
        mydb.commit()
        print(f"tblcm {len(data_to_insert_tuples)} record inserted and tblfiles - {con.rowcount} rows inserted successfully")
        #doCalc(file_date)
    except Exception as e:
        print("Error while connecting to MySQL:", e)

    finally:
        if mydb.is_connected():
            con.close()  # Close the cursor
            mydb.close()  # Close the connection
            #print("MySQL connection is closed")
    print(datetime.now())

def importNseOptionFile(p,f):
    import pandas as pd
    from datetime import datetime
    import pystock_conf as pc
    
    # Establish a connection to the MySQL database
    mydb = pc.getMSCon()  # Assumes pc.getMSCon() establishes the connection
    con = mydb.cursor()

    # Load the CSV file into a DataFrame
    #p='C:\\Users\\Hp\\OneDrive\\nseZips\\'
    #f='BhavCopy_NSE_FO_0_0_0_20241010_F_0000.csv'

    date_str = f.split('_')[6]
    date_obj = datetime.strptime(date_str, '%Y%m%d')
    file_date = date_obj.strftime('%Y-%m-%d')

    #print(file_date)


    #print(df.head())
    #exit()
    sql=f"select count(*) from tblfiles where fname='{f}'"
    res,df1=pc.getDF(sql)
    if df1.iloc[0,0]>0:
        print(f"{f} File already imported")
        return
    else:
        print(f"{f} importing in database........")
    pf = p  + f
    df = pd.read_csv(pf)
    # Select all the rows and necessary columns from the DataFrame to insert into MySQL
    data_to_insert = df[['TradDt', 'TckrSymb', 'FinInstrmNm', 'NewBrdLotQty', 'XpryDt', 'StrkPric', 'OptnTp', 'OpnPric', 'HghPric', 'LwPric', 
                        'ClsPric', 'LastPric', 'PrvsClsgPric', 'UndrlygPric', 'SttlmPric', 'OpnIntrst', 
                        'ChngInOpnIntrst', 'TtlTradgVol', 'TtlTrfVal', 'TtlNbOfTxsExctd']]

    # Step 3: Establish a MySQL connection and insert all rows from df
    try:
        sql_insert_query = """
        INSERT INTO tblfo (dt, sym, cont, lot, expdt, stk, opt, opn, hgh, low, 
                        cls, lst, pcls, cash, stlcls, oi, 
                        chg_oi, tvol, tval, notrn)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """


        # Create a list of tuples from the DataFrame (all rows)
        data_to_insert_tuples = [tuple(row) for row in data_to_insert.to_numpy()]

        # Execute the prepared statement with the list of tuples
        con.executemany(sql_insert_query, data_to_insert_tuples)
        mydb.commit()
        # Commit the changes to the database
        dt=datetime.now().date()
        #
        con.execute("INSERT INTO tblfiles (fname, idate, recs) VALUES (%s, %s, %s) ON DUPLICATE KEY UPDATE recs=%s,idate=%s", (f, dt, len(data_to_insert), len(data_to_insert),dt))
        mydb.commit()
        print(f"tblfo {len(data_to_insert_tuples)} record inserted and tblfiles - {con.rowcount} rows inserted successfully")
        #doCalc(file_date)
    except Exception as e:
        print("Error while connecting to MySQL:", e)

    finally:
        if mydb.is_connected():
            con.close()  # Close the cursor
            mydb.close()  # Close the connection
            #print("MySQL connection is closed")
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

def InsertCMDatafromDirectory():
    import os
    import pandas as pd
    directory_path = 'C:\\Users\\Hp\\OneDrive\\nseZips\\2024\\'
    i=0
    for filename in os.listdir(directory_path):
        if filename.startswith('BhavCopy_NSE_CM'):
            #print(directory_path," ",filename)
            importNseCashFile(directory_path,filename)
            i = i + 1
            
            #if i>500:
            #    break

def InsertFODatafromDirectory():
    import os
    import pandas as pd
    directory_path = 'C:\\Users\\Hp\\OneDrive\\nseZips\\2024\\'
    i=0
    for filename in os.listdir(directory_path):
        if filename.startswith('BhavCopy_NSE_FO'):
            #print(directory_path," ",filename)
            importNseOptionFile(directory_path,filename)
            i = i + 1
            #if i>500:
            #    break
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
    
if __name__ == "__main__":
    #p='C:\\Users\\Hp\OneDrive\\nseZips\\2024\\'
    #f='BhavCopy_NSE_FO_0_0_0_20241017_F_0000.csv'
    #importNseOptionFile(p,f)
    #InsertFODatafromDirectory()
    #doFOCalc(['2024-10-11'])
    #exit(1)
    #doFOCalc()
    InsertCMDatafromDirectory()

