#this scheduler runs every hour and runs the job

from datetime import datetime
from datetime import timedelta
from pytz import timezone
#import upd_gprice as Job_googQuote
#import upd_kite_price as Job_kiteQuote
#import getichart as Job_ichartData
#import getNewsFromApi as Job_APINews
import upd_price as upd_p

from time import gmtime, strftime
import time

class raxJobTime:
    #class variables defined in init method
    wd = ['Mon','Tue','Wed','Thu','Fri']
    def __init__(self):
        tm=datetime.now()
        tm = datetime(2020,11,22,16,00)    
        self.tm=tm
        self.hh=int(tm.strftime("%H"))
        self.mm=int(tm.strftime("%M"))
        self.d3=tm.strftime("%a")
        #print(self.d3)
        #h_add=timedelta(hours=9,minutes=30)
        #self.tm=tm-h_add
        #pass
    def isHour(self):
        #tm = datetime.now()
        tm = self.tm
        if int(self.mm)==00:
            return True
        else:
            return False
    def NseOpen(self):
        d3=self.d3
        hh=self.hh
        wd = self.wd
        if d3 in wd and hh <= 16:
            print("Market Open")
            return True
        else:
            print("Market Closed")
            return False
        #if ((d3!="Sat" and d3!="Sun") and (hh == 16 or hh==17 or hh==21)):


def checkRunKiteData(tm,hh,d3):
    print (tm,hh,d3)
    print("Just Enter checkRunGoogData", d3, datetime.now())
    if ((d3!="Sat" and d3!="Sun") and (hh <= 16 and hh>=8)):
        print("Started : Get Stock Google Quote " , datetime.now())
        Job_kiteQuote.getQuote("PF")
        Job_kiteQuote.getQuote("FO")
        print("Started : End Stock Google Quote " , datetime.now())


def checkRunGoogData(tm,hh,d3):
    print (tm,hh,d3)
    print("Just Enter checkRunGoogData", d3, datetime.now())
    if ((d3!="Sat" and d3!="Sun") and (hh <= 16 and hh>=8)):
        print("Started : Get Stock Google Quote " , datetime.now())
        Job_googQuote.getQuoteForPF()
        print("Started : End Stock Google Quote " , datetime.now())


def checkRuniChartData(tm,hh,d3):
    print("Just Enter checkRuniChartData", d3, datetime.now())
    print (tm,hh,d3)
    if ((d3!="Sat" and d3!="Sun") and (hh == 16 or hh==17 or hh==21)):
        print("Started : Get Stock Chart Date " , datetime.now())
        Job_ichartData.ProcessJob()
        print("END : Get Stock Chart Date " , datetime.now())
    
        

def checkRunAPINews(tm,hh,d3):
    print("Just Enter checkRunAPINews ", d3, datetime.now())
    if (hh == 6 or hh==16 ):
        print (tm,hh,d3)
        print("Started : Get Portfolio News " , datetime.now())
        Job_APINews.getPortfolioNews()
        print("End: Get Portfolio News " , datetime.now())

    if (hh == 6 or hh==12 or hh==18):
        print (tm,hh,d3)
        print("Started : Get Tech News " , datetime.now())
        Job_APINews.getTechNews()
        print("Finshed : Get Tech News " , datetime.now())

if __name__ == "__main__":
    #caltm = timezone("Asia/Dubai")
    #tm=tm.astimezone(caltm)
    #print("Time Zone Asia")
    jt = raxJobTime()
    print("Starting Rax Stock Jobs Manager",jt.tm)
    if (jt.NseOpen()==False and jt.isHour()):
        upd_p.UpdatePrice("PF") 
    
    #tm = datetime.strptime("12-Jun-2020 16:00","%d-%b-%Y %H:%M")
    #checkRunGoogData(tm,int(hh),d3)
    #checkRunKiteData(tm,int(hh),d3)
    #checkRuniChartData(tm,int(hh),d3)
    #checkRunAPINews(tm,int(hh),d3)
    #print("\nGMT: "+time.strftime("%a, %d %b %Y %I:%M:%S %p %Z", time.gmtime()))
    #print("Local: "+strftime("%a, %d %b %Y %I:%M:%S %p %Z\n"))



