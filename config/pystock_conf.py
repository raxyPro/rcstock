import mysql.connector
from datetime import datetime
from sqlalchemy import create_engine
import os
import pandas as pd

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
    
def getData(sql):
    try:
        con = getMSCon()
        c = con.cursor(dictionary=True)
        c.execute(sql)
        ret=c.fetchall()
        return True,ret
    except Exception as e:
        print("Error exeSQL" , str(e))
        return False,{}
    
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
def insertMany(sql,values):
    try:
        con = getMSCon()
        c = con.cursor()
        c.executemany(sql,values)
        con.commit()
        return True,con.cursor().rowcount
    except Exception as e:
        print("Error exeSQL" , str(e))
        return False,0
    
def getDataCon(sql,con):
    try:
        c = con.cursor(dictionary=True)
        c.execute(sql)
        ret=c.fetchall()
        return True,ret
    except Exception as e:
        print("Error exeSQL" , str(e))
        return False,{}
def exeSQLCon(sql,con):
    try:
        c = con.cursor()
        c.execute(sql)
        con.commit()
        return True
    except Exception as e:
        print("Error exeSQL" , str(e))
        return False





def getDataParam():
    current_file_path = os.path.abspath(__file__)
    current_directory = os.path.dirname(current_file_path)

    if (os.name=="nt"):
        #print(current_directory)
        f = open(current_directory+"\\pystock.config","r")
    else:
        f = open(current_directory+"//pystock.config","r")

    l = f.readline()
    f.close()
    h = l.split(",")[0]
    u = l.split(",")[1]
    p = l.split(",")[2]
    d = l.split(",")[3]
    pt = l.split(",")[4]
    return h,u,p,d,pt

def getMSCon():
    
    h,u,p,d,pt = getDataParam()
    #print(h,u,p,d)
    con=mysql.connector.connect(  host=h,  user=u,  password=p,  database = d,port=pt)
    return con

def GetSQALCon(srv):
    if srv=='Local':
        h,u,p,d,pt = getDataParam()
        engine = create_engine(f"mysql+pymysql://{u}:{p}@{h}/{d}",pool_recycle=3600)
        return engine

    if srv=='Production':
        pass

def getDataPath():
    print(os.getcwd())
    if "rcpro.in-stage" in os.getcwd():
        p = "C:\\raxWork\\rcpro. in -stage\\datafiles\\"
        return p
    if (os.name=="nt"):
        p = "C:\\Users\\Rampal\\Dropbox\\AppDev\\Projects\\rcpro.in\\datafiles\\"
        return p
    else:
        return "//home//rcprhkdi//rcpro.in//datafiles//"
def getXLDate(d):
    dt = datetime.fromordinal(datetime(1900, 1, 1).toordinal() + d - 2)
    tt = dt.timetuple()
    #print (dt)
    #print (tt)
    return dt


def getrows(conn, sql):
    cur = conn.cursor
    cur = conn.cursor()
    cur.execute(sql)
    rows = cur.fetchall()
    return rows


def TableExists(conn, table):
    sql = "SELECT name FROM sqlite_master WHERE type='table' AND name='" + table + "'";
    cur = conn.cursor()
    cur.execute(sql)
    rw = cur.fetchall()

    if len(rw) > 0:
        return True
    else:
        return False


if __name__  == "__main__":
    #con = getMSCon()
    #print(con)
    mydb = getMSCon()
    con = mydb.cursor()
    con.execute("select * from tblgroup")
    rows = con.fetchall()
    cols=[desc[0] for desc in con.description]
    df = pd.DataFrame(rows, columns=cols)
    print(df.head(10))
    #df = pd.read_sql(sql, con)