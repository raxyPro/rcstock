from datetime import datetime
from newsapi import NewsApiClient
import json

def testNewsAPI():
    t="Reliance Industries"
    newsapi = NewsApiClient(api_key='0afae0885b534615b93942744eddcf89')
    top_headlines = newsapi.get_everything(q=t, language='en')
    #print(top_headlines)
    
    s=json.dumps(top_headlines)
    top_headlines=json.loads(s)

    for news in top_headlines["articles"]:
        title = news["title"]
        if "Reliance" in title:
            source = news["source"]["name"]
            author = news["author"]
            pubdate = news["publishedAt"]
            print(pubdate,title[0:100])    
        
if __name__ == "__main__":
    testNewsAPI()
