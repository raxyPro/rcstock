def getCon():
    import mysql.connector
    mydb = mysql.connector.connect(  host="localhost",  user="rax",  password="512",  database = "stockdata")
    return mydb

def listStock(grp):
    try:
        import pandas as pd
        import pystock_conf as pc
        mydb = getCon()
        con=mydb.cursor()
        grp="all"
        cols='ncode,bcode,sname,icode'
        if grp == 'all':
            sql = f"select {cols} from tblstockmaster where ncode is not null"
        else:
            sql = f"select {cols} from tblstockmaster where ncode in(select ncode from tblgroup where grp='{grp}');"


        res,df=pc.getDF(sql)
        #df.to_csv(r'C:\Users\Hp\OneDrive\nseZips\screener-stock-master.csv', index = False)
        #df=pd.read_csv(r'C:\Users\Hp\OneDrive\nseZips\screener-stock-master.csv')
        #import tbldata as td
        #html_table = td.getTableVar()
        html_table = df.to_html(index=False, justify='center', classes='my-table', escape=False, table_id='tblstock')
        return html_table

    except Exception as e:
        print(e)
        return str(e)

def setInitialData():
    #print("hi")
    import pandas as pd

    # Step 1: Read the CSV file
    f = r'C:\Users\Hp\OneDrive\nseZips\screener-stock-master.csv'
    df = pd.read_csv(f)
    
    # Convert 'BSE Code' to string and remove '.0' suffix
    #df['BSE Code'] = df['BSE Code'].astype(int)
    
    #print(df.head())
    #exit(1)

    # Only select the 'tradedt' column (modify if the column name in the CSV is different)
    data_to_insert = df[['NSE Code', 'BSE Code','Name','Industry']]

    # Step 2: Establish a MySQL connection
    try:
        mydb = getCon()
        con=mydb.cursor()
        #exit(1)
        # Step 3: Insert each date into the 'tblfo' table
        for index, row in data_to_insert.iterrows():
            # Prepare the INSERT statement
            sql_insert_query = """INSERT INTO tblStockMaster (nseCode,bseCode,stkName,stkInd) VALUES (%s,%s,%s,%s)"""
            record_to_insert = tuple(row)
            # Execute the query with the 'tradedt' value
            con.execute(sql_insert_query, record_to_insert)
            
            # Commit the changes
            mydb.commit()
            print("Data inserted successfully")
        con.execute("UPDATE tblstockmaster SET bseCode = REPLACE(bseCode, '.0', '');")
        mydb.commit()


    except Exception as e:
        print("Error while connecting to MySQL", e)
    finally:        
        con.close()
        print("MySQL connection is closed")

    
if __name__ == '__main__':
    a=listStock()
    print(a)
    #getDataCon()
    #setInitialData()
 
    




