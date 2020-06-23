import brotli
import requests
from bs4 import BeautifulSoup
import mysql.connector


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

u="https://www.google.com/search?q=NSE:RELIANCE"  
#u="https://www.google.com/search?sxsrf=ALeKk02rN5HRVayhi3H3t4xN4nESMjA6dg%3A1592589132238&ei=TPvsXr-WDqaelwTXmLB4&q=NSE%3AACC&oq=NSE%3AACC&gs_lcp=CgZwc3ktYWIQAzoECAAQRzoECCMQJzoFCAAQkQI6BQgAELEDOgcIABCDARBDOgoIABCDARAUEIcCOgIIADoECAAQQzoHCAAQsQMQQ1DZvANYiMIDYN_GA2gAcAN4AIABmwKIAcsLkgEFMC40LjOYAQCgAQGqAQdnd3Mtd2l6&sclient=psy-ab&ved=0ahUKEwi_7P_ruI7qAhUmz4UKHVcMDA8Q4dUDCAw&uact=5"
r = requests.get(u,headers=head)
print(r.headers["Date"])
    #print(r)