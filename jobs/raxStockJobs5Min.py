#this scheduler runs every 5 Minutes
import DirConfig as DC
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
import upd_5_min as UPD5
#--------------------------


from time import gmtime, strftime, thread_time_ns
import time
import alertservice as aserv

class raxJobTime:
    #class variables defined in init method
    wd = ['Mon','Tue','Wed','Thu','Fri']
    
    def __init__(self):
        tm=datetime.now()
        #tm = datetime(2020,12,8,19,00)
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
    def isMinute(self,min): #
        #tm = datetime.now()
        tm = self.tm
        if (self.mm==0):
            return True;
        if (int(self.mm) % min ==0):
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
    #aserv.CheckOMAlert()
    #caltm = timezone("Asia/Dubai")
    #tm=tm.astimezone(caltm)
    #print("Time Zone Asia")
    log=SU.getLogger('raxStockJobs5Min','Jobs5Min.log')
    jt = raxJobTime()
    try:
        print("Starting Rax Stock Jobs Manager",jt.tm)
        if (jt.WeekDay and jt.isMinute(5) and  (jt.hh >= 9 and jt.hh <=16)):
            log.info("5 Minute Triggered - Starting getAlert()")
            aserv.CheckOMAlert()
            #UPD5.get5MinteData()
            #UPD5.getTradePosQuote("kite")
            #UPD5.getAlert()
            #upd_p.getQuote("PF")
            #UPD.updateportfolio()
            #ICD.ProcessTodayFile()

    except Exception as e:
        m=str(e)
        log.info(f"Error Occured {m}")