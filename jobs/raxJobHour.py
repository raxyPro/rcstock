#this scheduler runs every hour and runs the job
from datetime import datetime
from pytz import timezone
import upd_gprice as Job_googQuote
import upd_kite_price as Job_kiteQuote
import getichart as Job_ichartData
import getNewsFromApi as Job_APINews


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
    tm = datetime.now()
    print("Starting Rax Stock Hourly Jobs Manager",tm)
    #tm = datetime.strptime("12-Jun-2020 16:00","%d-%b-%Y %H:%M")
    caltm = timezone("Asia/Dubai")
    tm=tm.astimezone(caltm)

    hh=tm.strftime("%H")
    d3=tm.strftime("%a")

    #checkRunGoogData(tm,int(hh),d3)
    checkRunKiteData(tm,int(hh),d3)
    checkRuniChartData(tm,int(hh),d3)
    checkRunAPINews(tm,int(hh),d3)




