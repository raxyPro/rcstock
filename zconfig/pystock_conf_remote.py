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
    #localhost,rax,512,rcPro
    h = "localhost"
    u = "rcprhkdi_rax"
    p = "HostingSQL00$"
    d = "rcprhkdi_rcpro"
    pr = 3310
    
    #print(h,u,p,d)
    con=mysql.connector.connect(  host=h,  user=u,  password=p,  database = d , port=pr)
    return con

def getMSCon1():
    #localhost,rax,512,rcPro
    h = "localhost"
    u = "rax"
    p = "512"
    d = "rcPro"
    pr = 3306
    
    print(h,u,p,d,pr)
    con=mysql.connector.connect(  host=h,  user=u,  password=p,  database = d , port=pr)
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
    