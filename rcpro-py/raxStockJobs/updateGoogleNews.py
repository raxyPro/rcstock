#pip install GoogleNews
#pip install --upgrade GoogleNews
#https://pypi.org/project/GoogleNews/

from GoogleNews import GoogleNews
import bs4
from bs4 import BeautifulSoup as soup
from urllib.request import urlopen
import mysql.connector
import csv
from datetime import datetime
from decimal import Decimal


def getNews(n):
    googlenews = GoogleNews()
    googlenews = GoogleNews(lang='en')
    googlenews.setlang('en')
    googlenews = GoogleNews(period='d')
    #googlenews = GoogleNews(start='02/01/2020',end='02/28/2020')
    googlenews.search(n)
    res=googlenews.result()
    return res

        
        
mydb = mysql.connector.connect(  host="localhost",  user="rax",  password="512",  database = "rcpro")

con = mydb.cursor()
sql = """SELECT p.id as PID,p.iccode,s.nsecode,s.stName , p.bprice, p.qty from tblportfolio p
LEFT Join tblstockmaster s ON p.iccode = s.iccode

"""

con.execute(sql)
res = con.fetchall()

news_ctr = 0

for r in res:  
    id1=r[0]
    ic=r[1]
    ns=r[2]
    st=r[3]
    bPrice=r[4]
    qt=r[5]
    print(st)
    resn = getNews(st)
    
    
    for news1 in resn:
        con1 = mydb.cursor(prepared=True)    
        print(news1)
        nm = news1["media"]
        nt = news1["title"]
        print(nt)
        sql = "select id, nsecode,newsMedia,newsTitle from tblgooglenews where nsecode=%s and newsmedia=%s and newsTitle=%s"
        try:
            con1.execute(sql,(ns,nm,nt,))
            res1 = con1.fetchall()
        except Exception as e:
            print("error in below sql",e,(ns,nm,nt,))
            print(sql)  
            break  
        con1 = mydb.cursor(prepared=True)
        if not res1:
            sql = "INSERT INTO tblgooglenews (nsecode,newsMedia,newsTitle) values (%s, %s, %s)" 
            #sql = f"insert into tblgooglenews (nsecode,newsMedia,newsTitle) values ('{ns}','{nm}','{nt}')"
            try:
                con1.execute(sql,(ns,nm,nt,))
                mydb.commit()
            except:
                print("error in below sql",(ns,nm,nt,))
                print(sql)  
                break  
        dt = news1["date"]
        ds = news1["desc"]
        lk = news1["link"]
        ig = news1["img"]
        
        sql = f"update tblgooglenews  set newsDate=%s,newsDesc=%s,newsLink=%s,newsImg=%s"
        sql = sql + f" where nsecode=%s and newsMedia=%s and newsTitle=%s"
        con1 = mydb.cursor(prepared=True)
        try:
            con1.execute(sql,(dt,ds,lk,ig,ns,nm,nt))
            mydb.commit()
        except:
            print("error in below sql")
            print(sql)    
            break
        news_ctr = news_ctr + 1   
        con1.close()

print("News Updated Complted ",news_ctr)
con.close()
con1.close()
mydb.close()