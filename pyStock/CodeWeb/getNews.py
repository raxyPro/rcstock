#https://pythonprogramming.net/introduction-scraping-parsing-beautiful-soup-tutorial/
#https://www.pluralsight.com/guides/web-scraping-with-beautiful-soup
#pip install BeautifulSoup4
#pip  install lxml
#import bs4 as bs
import bs4 as bs
import requests

URL = 'https://www.google.com/search?pz=1&cf=all&ned=us&hl=en&tbm=nws&gl=us&as_q={query}&as_occt=any&as_drrb=b&as_mindate={month}%2F%{from_day}%2F{year}&as_maxdate={month}%2F{to_day}%2F{year}&tbs=cdr%3A1%2Ccd_min%3A3%2F1%2F13%2Ccd_max%3A3%2F2%2F13&authuser=0'


def run(**params):
    response = requests.get(URL.format(**params))
    #print (response.content, response.status_code)
    c = response.text 
    fobj = open("news.html", "w")
    fobj.write (c)
    fobj.close()
    #soup = bs.BeautifulSoup(c,'lxml')
    soup = bs.BeautifulSoup(c, 'html.parser')

    print(soup.title)
    #print(soup.find_all('p'))
    for url in soup.find_all('a'):
        print(url.get('href'))
    #mydivs = soup.findAll("div", {"class": "BNeawe"})    
    #for dv in mydivs:
    #    print(dv.get_text())


#news_to_search="NSE:RELIANCE"
news_to_search="State Bank of India"
run(query=news_to_search, month=3, from_day=2, to_day=2, year=13)
#run(query="Reliance Industries", month=3, from_day=2, to_day=2, year=13)