#https://pynative.com/python-mysql-execute-parameterized-query-using-prepared-statement/
#https://dev.mysql.com/doc/connector-python/en/connector-python-api-mysqlcursorprepared.html
import mysql.connector
import sys

mydb = mysql.connector.connect(  host="localhost",  user="rax",  password="512",  database = "rcpro")
con = mydb.cursor()



from GoogleNews import GoogleNews
import bs4
from bs4 import BeautifulSoup as soup
from urllib.request import urlopen
import mysql.connector
import csv
from datetime import datetime
from decimal import Decimal


if __name__  == "__main__":
    googlenews = GoogleNews()
    googlenews = GoogleNews(lang='en')
    googlenews.setlang('en')
    googlenews = GoogleNews(period='d')
    #googlenews = GoogleNews(start='02/01/2020',end='02/28/2020')
    googlenews.search("Reliance Industries")
    res=googlenews.result()
    #print(res)
    for news1 in res:
        i = news1["title"].find("Reliance") 
        #print(news1["title"])
        if i >=0:  print(news1["title"])
            

if __name__  == "__main1__":
    ns="RELIANCE1"
    sql = f"select nsecode,o_p,data_dt from stockdata where nsecode='{ns}'"
    con.execute(sql)
    count = con.rowcount
    print(count)
    res1 = con.fetchall()
    print(res1)
    print(res1.count(ns))
    if not res1:
        print("no record returned")
    else:
        print("record returned")
    mydb.close()
  
if __name__  == "__main2__":
    con1 = mydb.cursor(prepared=True)
    #sql = "insert into test(testcol,testcol1) values (%s,%s)"
    sql = "update test set testcol=%s"
    try:
        t = "rampal how dare you, how dare ''''''you"
        con1.execute(sql,(t,))
        mydb.commit()
        print("success")
    except Exception  as e:
        print("error",str(e))


