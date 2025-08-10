import feedparser
#u = "https://timesofindia.indiatimes.com/rssfeedstopstories.cms"
u = "https://economictimes.indiatimes.com/rssfeedstopstories.cms"
NewsFeed = feedparser.parse(u)
entry = NewsFeed.entries[1]


for k in entry.keys():
    print(k)
    print(entry[k])
