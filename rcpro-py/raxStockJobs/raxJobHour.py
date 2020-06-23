#this scheduler runs every hour and runs the job
from datetime import datetime
from pytz import timezone
import updateQuoteFromGoogle as googQuote

def checkRunGoogData(tm,hh,d3):
    print (tm,hh,d3)
    if ((d3!="Sat" and d3!="Sun") and (hh <= 16 and hh>=8)):
        print("safe to run get google data")
        googQuote.getQuoteForPF()
    else:
        print("it is not the time to run the google data")


if __name__ == "__main__":
    tm = datetime.now()
    print("this is rax scheduler called at",tm)
    #tm = datetime.strptime("12-Jun-2020 16:00","%d-%b-%Y %H:%M")
    caltm = timezone("Asia/Dubai")
    tm=tm.astimezone(caltm)

    hh=tm.strftime("%H")
    d3=tm.strftime("%a")
    checkRunGoogData(tm,int(hh),d3)

if __name__ == "__main2__":
    today = datetime.now()
    print(today)
    print('Type :- ',type(today))


    tm = datetime.now()
    print(tm)


    utc = timezone('UTC')
    print(utc)
    loc = utc.localize(datetime.now())
    print(loc)

    caltm = timezone("Asia/Calcutta")
    tm=tm.astimezone(caltm)

    hh=tm.strftime("%H")
    d3=tm.strftime("%a")

    print(hh,d3)


