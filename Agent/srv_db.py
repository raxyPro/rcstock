import mysql.connector
import agent_config as ac
import pandas as pd
def getMSCon():

    con_str = ac.get_config()['mysqlcon']
    #print(con_str)
    h = con_str['host']
    u = con_str['user']
    p = con_str['password']
    d = con_str['database']
    pt = con_str['port']
    con=mysql.connector.connect(  host=h,  user=u,  password=p,  database = d,port=pt)
    return con


def getDF(sql):
    try:
        #example, l = pc.getDF("select ncode from tblgroup where grp='Nifty50' limit 5")[1]['ncode'].tolist()
        #example, res,df-getDF("select * from tblgroup where grp='Nifty50' limit 5") in df you get dataset
        mydb = getMSCon()
        con = mydb.cursor()
        con.execute(sql)
        rows = con.fetchall()
        cols=[desc[0] for desc in con.description]
        df = pd.DataFrame(rows, columns=cols)
        #print(df.head(10))
        con.close()
        mydb.close()
        return True, df
    except Exception as e:
        print("Error getDF", str(e))
        return False, pd.DataFrame()

def getDFNew(con, sql):
    try:
        #example, l = pc.getDF("select ncode from tblgroup where grp='Nifty50' limit 5")[1]['ncode'].tolist()
        #example, res,df-getDF("select * from tblgroup where grp='Nifty50' limit 5") in df you get dataset
        cursor = con.cursor()
        cursor.execute(sql)
        rows = cursor.fetchall()
        cols=[desc[0] for desc in cursor.description]
        df = pd.DataFrame(rows, columns=cols)
        #print(df.head(10))
        return True, df
    except Exception as e:
        print("Error getDF", str(e))
        return False, pd.DataFrame()
    
def exeSQL(sql):
    try:
        con = getMSCon()
        c = con.cursor()
        c.execute(sql)
        con.commit()
        return True
    except Exception as e:
        print("Error exeSQL" , str(e))
        return False

def fetchone(con,sql, params):
    try:
        c = con.cursor()
        c.execute(sql, params)
        row = c.fetchone()
        return row
    except Exception as e:
        print("Error fetchone", str(e))
        return None    

def execute(con, sql, params):
    try:
        c = con.cursor()
        c.execute(sql, params)
        con.commit()
        return True
    except Exception as e:
        print("Error execute", str(e))
        return False

if __name__ == "__main__":
    con=getMSCon()
    if con.is_connected():
        print("Connected to MySQL database")
    else:
        print("Connection to MySQL database failed")    