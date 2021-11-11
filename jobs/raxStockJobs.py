#this scheduler runs every hour and runs the job

import DirConfig as DC #this should be first important in each file
from datetime import datetime

from datetime import timedelta
from pytz import timezone
#import upd_gprice as Job_googQuote
#import upd_kite_price as Job_kiteQuote
#import getNewsFromApi as Job_APINews

#---------Custom Imports
import upd_price as upd_p
import upd_pfdata as UPD
import ServiceiChart as ICD
import ServiceUtil as SU
import dataservice as ds
#--------------------------


from time import gmtime, strftime
import time

class raxJobTime:
    #class variables defined in init method
    wd = ['Mon','Tue','Wed','Thu','Fri']
    
    def __init__(self):
        tm=datetime.now()
        tm = datetime(2020,12,8,19,00)
        self.tm=tm
        self.hh=int(tm.strftime("%H"))
        self.mm=int(tm.strftime("%M"))
        self.d3=tm.strftime("%a")
        if self.d3 in self.wd:
            self.WeekDay = True
        else:
            self.WeekDay = False
        #print(self.d3)
        #h_add=timedelta(hours=9,minutes=30)
        #self.tm=tm-h_add
        #pass
    def isHour(self): # 
        #tm = datetime.now()
        tm = self.tm
        if int(self.mm)<5:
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

if __name__ == "__main__":
    #caltm = timezone("Asia/Dubai")
    #tm=tm.astimezone(caltm)
    #print("Time Zone Asia")


    jt = raxJobTime()
    log=SU.getLogger('raxStockJobs','StockJobs.log')
    log.info(f"Entering Rax Stock Jobs Manager{jt.tm}")

    DEBUG_X = True
    print("Entering Rax Stock Jobs Manager",jt.tm)
    if (jt.WeekDay and jt.isHour() and  (jt.hh >= 17 and jt.hh <=21)) or DEBUG_X:
        #upd_p.getQuote("PF")
        #UPD.updateportfolio()
        ICD.getTodayiChartFile()
        ds.getDataCashEOD()
        #Job_APINews.getPortfolioNews()
    if (jt.isHour()):
        print("Processing the Getting API News API")
        #Job_APINews.getTechNews()
