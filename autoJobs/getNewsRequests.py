#reference - https://www.programcreek.com/python/example/103280/brotli.decompress
import brotli
import requests
from bs4 import BeautifulSoup
import mysql.connector
from datetime import datetime
from newsapi import NewsApiClient

if __name__ == "__main__":




    newsapi = NewsApiClient(api_key='0afae0885b534615b93942744eddcf89')

    # /v2/top-headlines
    top_headlines = newsapi.get_everything(q='blockchain', language='en')

    print(type(top_headlines))
    print(type(top_headlines["articles"]))
    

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
