#reference - https://www.programcreek.com/python/example/103280/brotli.decompress
import brotli
import requests
from bs4 import BeautifulSoup
import mysql.connector
from datetime import datetime
from newsapi import NewsApiClient
import pickle
import pystock_conf as pyConf
import json
from GoogleNews import GoogleNews

# use google client
if __name__  == "__main1__":
    googlenews = GoogleNews()
    googlenews = GoogleNews(lang='en')
    googlenews.setlang('en')
    #googlenews = GoogleNews(period='d')
    #googlenews = GoogleNews(start='02/01/2020',end='06/25/2020')
    googlenews.search("Reliance+Industries")
    res=googlenews.result()
    print(res)
    for news1 in res:
        i = news1["title"].find("Reliance") 
        print(news1["title"])
        #if i >=0:  print(news1["title"])
            
# use requests google client

if __name__  == "__main__":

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

    head = {'Accept-Language': 'en-US,en;q=0.9,und;q=0.8'}
    #u="https://www.rediff.com"
    #u = "https://www.nseindia.com/get-quotes/equity?symbol=ACC"
    #u = "https://www1.nseindia.com/live_market/dynaContent/live_watch/get_quote/GetQuote.jsp?symbol=ACC&illiquid=0&smeFlag=0&itpFlag=0"
    #u = "http://localhost/rcpro-ng/test1.php"
    u="https://www.google.com/search?q=ISRO&tbm=nws&sa=X"
    #u="https://www.google.com/search?sxsrf=ALeKk02rN5HRVayhi3H3t4xN4nESMjA6dg%3A1592589132238&ei=TPvsXr-WDqaelwTXmLB4&q=NSE%3AACC&oq=NSE%3AACC&gs_lcp=CgZwc3ktYWIQAzoECAAQRzoECCMQJzoFCAAQkQI6BQgAELEDOgcIABCDARBDOgoIABCDARAUEIcCOgIIADoECAAQQzoHCAAQsQMQQ1DZvANYiMIDYN_GA2gAcAN4AIABmwKIAcsLkgEFMC40LjOYAQCgAQGqAQdnd3Mtd2l6&sclient=psy-ab&ved=0ahUKEwi_7P_ruI7qAhUmz4UKHVcMDA8Q4dUDCAw&uact=5"
    r = requests.get(u,headers=head)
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
    #print(type(list(soup.children)))
    i=0
    #lst = list(soup.children)[1]
    #lst = soup.find_all('div',class_="ZINbbc xpd O9g5cc uUPGi")
    #lst1 =  lst.find_all('div',class_="BNeawe UPmit AP7Wnd")
    #print(lst1)
    #for l in lst:        print(i,l)        i +=1
    #soup = BeautifulSoup(str1, 'lxml')
    #print(soup.prettify())
    #frm1 = soup.find(id="knowledge-finance-wholepage__entity-summary")
    #print(help(frm1))
    f = open("news1.htm","w+")
    f.write(soup.prettify())
    #f.write(frm1.text)
    #f.write(help(frm1))
    f.close 



#print(r.text)