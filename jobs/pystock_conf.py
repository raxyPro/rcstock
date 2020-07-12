import mysql.connector
import os
def getMSCon():
    if (os.name=="nt"):
        f = open("C:\\Users\\Rampal\\Dropbox\\AppDev\\Projects\\rcpro.in\\pystock.config","r")
    else:
        f = open("//home//rcprhkdi//rcpro.in//jobs//pystock.config","r")
    l = f.readline()
    f.close()
    h = l.split(",")[0]
    u = l.split(",")[1]
    p = l.split(",")[2]
    d = l.split(",")[3]
    #print(h,u,p,d)
    con=mysql.connector.connect(  host=h,  user=u,  password=p,  database = d)
    return con

def getDataPath():
    if (os.name=="nt"):
        p = "C:\\Users\\Rampal\\Dropbox\\AppDev\\Projects\\rcpro.in\\datafiles\\"
        return p
    else:
        return "//home//rcprhkdi//rcpro.in//datafiles//"


if __name__  == "__main__":
    con = getMSCon()
    print(con)