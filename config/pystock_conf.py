import mysql.connector
from datetime import datetime
import os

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

def getMSCon():
    if (os.name=="nt"):
        f = open("C:\\Users\\Rampal\\Dropbox\\AppDev\\Projects\\rcpro.in\\config\\pystock.config","r")
    else:
        f = open("//home//rcprhkdi//rcpro.in//jobs//pystock.config","r")
    l = f.readline()
    f.close()
    h = l.split(",")[0]
    u = l.split(",")[1]
    p = l.split(",")[2]
    d = l.split(",")[3]
    pt = l.split(",")[4]
    #print(h,u,p,d)
    con=mysql.connector.connect(  host=h,  user=u,  password=p,  database = d,port=pt)
    return con

def getDataPath():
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
    

if __name__  == "__main__":
    con = getMSCon()
    print(con)