#get teh news from API - does not work as impressive as direct search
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



def getSaveNews(newskey,newstopic):
    newsapi = NewsApiClient(api_key='0afae0885b534615b93942744eddcf89')
    top_headlines = newsapi.get_everything(q=newstopic, language='en')

    s=json.dumps(top_headlines)
    top_headlines=json.loads(s)

    #top_headlines = unicodeToHTMLEntities(str(top_headlines))        
    
    #print(u'top_headlines)
    #if "DABUR" in newskey:
    f = open("news.txt","w+")
    #print(s)
    f.write(s)
    f.close()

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
        #print(sql)
        #print("-------------------------------------------------")
        mydb = pyConf.getMSCon()
        con = mydb.cursor(prepared=True)
        #print("1)",newskey,"2)",title,"3)",author,"4)",source,"5)",content,"6)",url,"7)",urlimage,"8)",pubdate,"9)",desc)
        try:
            con.execute(sql,(newskey,title,author,source,content,url,urlimage,pubdate,desc))
            mydb.commit()
            #print("Record Inserted Successfull" , newskey,title)
            print("Record Inserted Successfull" , newskey)
        except Exception as e:
            #print(type(e))
            if str(e).index("Duplicate"):
                #print("Duplicate")
                pass
            else:
                print("Error while inserting news",e)
                break

def getPortfolioNews():
    mydb = pyConf.getMSCon()
    c = mydb.cursor()
    sql = """SELECT p.id as PID,p.iccode,s.nsecode,s.stName , p.bprice, p.qty from tblportfolio p
    LEFT Join tblstockmaster s ON p.iccode = s.iccode
    """
    c.execute(sql)
    res = c.fetchall()
    for r in res:  
        id1=r[0]
        ic=r[1]
        ns=r[2]
        st=r[3]
        bPrice=r[4]
        qt=r[5]
        st  = st.replace(" ","+")
        getSaveNews("STOCK:"+ns,st)

def getTechNews():
    key = "banking:uae"
    topic = "banking+uae"
    getSaveNews(key,topic)
    key = "blockchain:uae"
    topic = "blockchain+uae"
    getSaveNews(key,topic)    

if __name__ == "__main__":
    #-----------------------stock portfolio news
    getPortfolioNews()
    #-----------------------get technews news
    getTechNews()

    