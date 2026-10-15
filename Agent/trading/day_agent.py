# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------
import sys
import logging,os,json,time
from datetime import datetime

from flask import Flask 
import srv_config as ac

# Setup logger
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.FileHandler(str(agent_env.LOG_DIR / "agent_day.log")),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

logger.info(datetime.now().strftime("Logger Starts is %A, %d %B %Y %I:%M:%S %p"))

print(sys.argv)
if len(sys.argv) > 1:
    now = datetime.now()
    
    dd,mt,yyyy,hh,mm=map(int,sys.argv[1].split(':')) #19:09:25:09:2023
    print("dd,mt,yyyy,hh,mm",dd,mt,yyyy,hh,mm)
    date_to_consider = now.replace(day=dd, month=mt, year=yyyy, hour=hh, minute=mm, second=0, microsecond=0)
else:
    date_to_consider = datetime.now()

print("Date to consider is ",date_to_consider)
tmp_file = str(agent_env.AGENT_DIR / 'temp' / date_to_consider.strftime('%Y-%m-%d'))
if not os.path.exists(tmp_file):
    os.makedirs(tmp_file, exist_ok=True)
tmp_file = tmp_file + _os.sep



    # Add your market open tasks here
class DayAgent:
    def __init__(self):
        self.it_is_5am = False
        self.market_open = True
        
    def setVars(self, dt):
        hh = dt.hour
        mm = dt.minute
        self.hour=hh
        self.minute=mm
        if hh >= 5:
            self.it_is_5am = True
        # Market is open only on weekdays (Monday=0, Sunday=6)
        if dt.weekday() >= 5:
            self.market_open = False
        elif (hh > 9 or (hh == 9 and mm >= 15)) and (hh < 15 or (hh == 15 and mm <= 30)):
            self.market_open = True
        else:
            self.market_open = False


def main():
    global day_tasks, oDayTask, oda
    oda = DayAgent()
    oda.setVars(date_to_consider)
    #logger.info(f"It is 5am: {oda.it_is_5am}  Market open: {oda.market_open}")

    import day_tasks 
    oDayTask=day_tasks.dayTask()
    oDayTask.logr=logger
    oDayTask.tmpfile=tmp_file
    oDayTask.hour=oda.hour
    oDayTask.minute=oda.minute



    if oda.it_is_5am:
        oDayTask.do5am()

    if oda.hour==9 and oda.minute==15 >0:
        if oda.market_open:
            oDayTask.doMarketOpen()
            oDayTask.doPosAnalysis()

    if oda.hour>=10 and oda.hour<=15:
        if oda.market_open:
            oDayTask.doPosAnalysis()
            oDayTask.doMarketHour()

    if oda.hour>15 :
        if oda.market_open:
           oDayTask.doPosAnalysis()
           oDayTask.doAlertMarketClose()


if __name__ == "__main__":
    main()
