#get goodl news using googlenews package
#the package does not work on name cheap server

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
import requests
from bs4 import  BeautifulSoup
import lx as lx

def getNews(n):
    googlenews = GoogleNews()
    googlenews = GoogleNews(lang='en')
    googlenews.setlang('en')
    googlenews = GoogleNews(period='d')
    #googlenews = GoogleNews(start='02/01/2020',end='02/28/2020')
    googlenews.search(n)
    res=googlenews.result()
    return res

def getNews_method2(n):

    head= \
    {'Connection': 'keep-alive', \
    'Cache-Control': 'max-age=0', \
    'Upgrade-Insecure-Requests': '1', \
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/83.0.4103.106 Safari/537.36', \
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.9' , \
    'Sec-Fetch-Site': 'none', \
    'Sec-Fetch-Mode': 'navigate', \
    'Sec-Fetch-User': '?1', \
    'Sec-Fetch-Dest': 'document', \
    'Accept-Encoding': 'gzip, deflate, br', \
    'Accept-Language': 'en-US,en;q=0.9,und;q=0.8'}

    head = {}
    head['Accept-Language'] = 'en-US,en;q=0.9,und;q=0.8'
    head['accept-encoding'] =  'identity'
    head['User-Agent'] = "Mozilla/5.0 (Windows NT 6.1; WOW64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/ 58.0.3029.81 Safari/537.36"

    USER_AGENT = "Mozilla/5.0 (Windows NT 6.1; WOW64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/ 58.0.3029.81 Safari/537.36"
    SEARCH_URL = "https://google.com/search"
    RESULT_SELECTOR = ".srg h3.r a"
    TOTAL_SELECTOR = "#resultStats"
    RESULTS_PER_PAGE = 10
    DEFAULT_HEADERS = [
            ('User-Agent', USER_AGENT),
            ("Accept-Language", "en-US,en;q=0.5"),
        ]

    u=f"https://www.google.com/search?q={n}&tbm=nws&sa=X"
    #u="https://www.google.com/search?sxsrf=ALeKk02rN5HRVayhi3H3t4xN4nESMjA6dg%3A1592589132238&ei=TPvsXr-WDqaelwTXmLB4&q=NSE%3AACC&oq=NSE%3AACC&gs_lcp=CgZwc3ktYWIQAzoECAAQRzoECCMQJzoFCAAQkQI6BQgAELEDOgcIABCDARBDOgoIABCDARAUEIcCOgIIADoECAAQQzoHCAAQsQMQQ1DZvANYiMIDYN_GA2gAcAN4AIABmwKIAcsLkgEFMC40LjOYAQCgAQGqAQdnd3Mtd2l6&sclient=psy-ab&ved=0ahUKEwi_7P_ruI7qAhUmz4UKHVcMDA8Q4dUDCAw&uact=5"
    r = requests.get(u,headers=head)
    print(r.headers)
    #r = requests.get(u)
    #print(r.headers)
    #print(r.text)
    str1 = r.text
    f = open("news.htm","w+")
    #str1=str(r.headers)
    #str1 = str(brotli.decompress(r.content))
    #print(str1)
    f.write(str1)
    f.close 

    soup = BeautifulSoup(str1, 'html.parser')
    pht =  soup.prettify()  # pretified HTML
    f = open("news1.htm","w+")
    #print(soup.prettify())
    f.write(pht)
    f.close 
    return lx.parseNewsLX()
    #print(type(list(soup.children)))
    #i=0
    #lst = list(soup.children)[1]
    #lst = soup.find_all('div',class_="ZINbbc xpd O9g5cc uUPGi")
    #lst1 =  lst.find_all('div',class_="BNeawe UPmit AP7Wnd")
    #print(lst1)
    #for l in lst:        print(i,l)        i +=1
    #soup = BeautifulSoup(str1, 'lxml')
    #print(soup.prettify())
    #frm1 = soup.find(id="knowledge-finance-wholepage__entity-summary")
    #print(help(frm1))
    #f.write(frm1.text)
    #f.write(help(frm1))
    

if __name__ == "__main__" :
    #getNews_method2("State+Bank+of+India")
    r = getNews("sholay+movie+review")
    print(r)
    #for n in r:
    #    print (n["title"])
if __name__ == "__main1__" :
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
        print(resn)
        for nitm in resn:
            print(type(nitm))
        break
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