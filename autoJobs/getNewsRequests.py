#reference - https://www.programcreek.com/python/example/103280/brotli.decompress
import brotli
import requests
from bs4 import BeautifulSoup
import mysql.connector
from datetime import datetime
from newsapi import NewsApiClient
import pickle
import pystock_conf as pyConf

def saveNewsToDB(newsKey,top_headlines):
    for news in top_headlines["articles"]:
        source = news["source"]["name"]
        author = news["author"]
        title = news["title"]
        desc = news["description"]
        url = news["url"]
        urlimage = news["urlToImage"]
        pubdate = news["publishedAt"]
        content = news["content"]

        #,desc,url,urlimage,pubdate,content)"
        sql = "insert into tblnewsapi (newskey,title,author,source,content,url,urlimage,pubdate,ndesc)"
        sql = sql +  " values (%s,%s,%s,%s,%s,%s,%s,%s,%s)" 
        print(sql)
        print("-------------------------------------------------")
        mydb = pyConf.getMSCon()
        con = mydb.cursor(prepared=True)
        #print("Source=",source)
        #print("author=",author)
        
        #print("desc=",desc)
        #print("url=",url)
        #print("urlimage=",urlimage)
        #print("pubdate=",pubdate)
        #print("content=",content)

        #con.execute(sql,(source,author,title,desc,url,urlimage,pubdate,content))
        #newskey="BlockChain"
        print("title=",title)
        #con.execute(sql,(newskey, source,author,title,desc,url,urlimage,pubdate,content))
        try:
            con.execute(sql,(newskey,title,author,source,content,url,urlimage,pubdate,desc))
            mydb.commit()
        except:
            pass

if __name__ == "__main__":

    newsapi = NewsApiClient(api_key='0afae0885b534615b93942744eddcf89')
    # /v2/top-headlines
    top_headlines = newsapi.get_everything(q='Reliance+Industries', language='en')
    
    #f = open("news.dict","wb+")
    #pickle.dump(top_headlines, file=f)
    #---- below is to save the google data to file
    f = open("news.dict","wb+")
    f.write(str(top_headlines).encode("utf-8"))
    f.close()
    saveNewsToDB("STOCK:RELIANCE",top_headlines)
    #print(type(top_headlines))
    #print(type(top_headlines["articles"]))
    #print(top_headlines)
    #print(len(top_headlines["articles"]))
    #print(top_headlines["articles"][0])
    #saveNewsToDB(top_headlines)

if __name__ == "__main1__":

    thisdict = {
    "brand": "Ford",
    "model": "Mustang",
    "year": 1964
    }
    print(thisdict)
    print(type(thisdict))
    f = open("news.dict","r")
    top_headlines=f.readlines()
    f.close()
    
    news={'source': {'id': 'techcrunch', 'name': 'TechCrunch'}, 'author': 'Manish Singh', 'title': 'India’s Reliance Jio Platforms sells $1.5 billion stake to the Public Investment Fund', 'description': 'Billionaire Mukesh Ambani has found yet another high-profile firm to write a massive check to his telecom venture Reliance Jio Platforms at the height of a global pandemic. Saudi Arabia’s Public Investment Fund,\xa0one of the largest and most impactful sovereign…', 'url': 'http://techcrunch.com/2020/06/18/indias-reliance-jio-platforms-sells-1-5-billion-stake-to-the-public-investment-fund/', 'urlToImage': 'https://techcrunch.com/wp-content/uploads/2020/04/GettyImages-1194806874.jpg?w=600', 'publishedAt': '2020-06-18T10:59:52Z', 'content': 'Billionaire Mukesh Ambani has found yet another high-profile firm to write a massive check to his telecom venture Reliance Jio Platforms at the height of a global pandemic.\r\nSaudi Arabias Public Inve… [+2485 chars]'}
    print(type(news))
    source = news["source"]["name"]
    author = news["author"]
    title = news["title"]
    desc = news["description"]
    url = news["url"]
    urlimage = news["urlToImage"]
    pubdate = news["publishedAt"]
    content = news["content"]

    #,desc,url,urlimage,pubdate,content)"
    sql = "insert into tblnewsapi (newskey,title,author,source,content,url,urlimage,pubdate,ndesc)"
    sql = sql +  " values (%s,%s,%s,%s,%s,%s,%s,%s,%s)" 
    print(sql)
    print("-------------------------------------------------")
    mydb = pyConf.getMSCon()
    con = mydb.cursor(prepared=True)
    #print("Source=",source)
    #print("author=",author)
    #print("title=",title)
    #print("desc=",desc)
    #print("url=",url)
    #print("urlimage=",urlimage)
    #print("pubdate=",pubdate)
    #print("content=",content)

    #con.execute(sql,(source,author,title,desc,url,urlimage,pubdate,content))
    newskey="BlockChain"
    #con.execute(sql,(newskey, source,author,title,desc,url,urlimage,pubdate,content))
    con.execute("truncate table tblnewsapi")
    mydb.commit()
    con.execute(sql,(newskey,title,author,source,content,url,urlimage,pubdate,desc))
    mydb.commit()




if __name__ == "__main2__":

    url = ('http://newsapi.org/v2/everything?'
       'q=State Bank of India&'
       'from=2020-06-21&'
       'sortBy=popularity&'
       'apiKey=0afae0885b534615b93942744eddcf89')

    response = requests.get(url)

    print (response.json())

if __name__ == "__main1__":
    
    url = ('http://newsapi.org/v2/top-headlines?'
       'country=us&'
       'apiKey=0afae0885b534615b93942744eddcf89')
    response = requests.get(url)
    print (response.json())

if __name__ == "__main1__":

    sym = sym.upper()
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



    #u="https://www.rediff.com"
    #u = "https://www.nseindia.com/get-quotes/equity?symbol=ACC"
    #u = "https://www1.nseindia.com/live_market/dynaContent/live_watch/get_quote/GetQuote.jsp?symbol=ACC&illiquid=0&smeFlag=0&itpFlag=0"
    #u = "http://localhost/rcpro-ng/test1.php"
    #u="https://www.google.com/search?q="  + sym
    u= "https://news.google.com/search?q=reliance%20industries&hl=en-US&gl=US&ceid=US%3Aen"
    #u="https://www.google.com/search?sxsrf=ALeKk02rN5HRVayhi3H3t4xN4nESMjA6dg%3A1592589132238&ei=TPvsXr-WDqaelwTXmLB4&q=NSE%3AACC&oq=NSE%3AACC&gs_lcp=CgZwc3ktYWIQAzoECAAQRzoECCMQJzoFCAAQkQI6BQgAELEDOgcIABCDARBDOgoIABCDARAUEIcCOgIIADoECAAQQzoHCAAQsQMQQ1DZvANYiMIDYN_GA2gAcAN4AIABmwKIAcsLkgEFMC40LjOYAQCgAQGqAQdnd3Mtd2l6&sclient=psy-ab&ved=0ahUKEwi_7P_ruI7qAhUmz4UKHVcMDA8Q4dUDCAw&uact=5"
    r = requests.get(u,headers=head)
    #print(r.headers)
    #print(r)
    f = open("C:\\xampp\\htdocs\\rcpro-ng\\GoogleNews.html","wb+")
    #str1=str(r.headers)
    #print(r.content)
    #str1 = str(brotli.decompress(r.content))
    #print(str1)
    f.write(r.content)
    f.close 
