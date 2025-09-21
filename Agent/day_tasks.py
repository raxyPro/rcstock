import json
import os
from datetime import datetime

class dayTask():
    logr=None
    tmpfile=None
    hour=0
    minute=0
    def __init__(self):
        self.logr = None
        self.tmpfile = None
    def do5am(self):
        json_file = self.tmpfile + "5am_tasks.json"
        if not os.path.exists(json_file):
            data = {
                "event": "5am",
                "datetime": datetime.now().isoformat(),
                "description": "good morning start your day"
            }
            with open(json_file, "w") as f:
                json.dump(data, f, indent=4)
            self.logr.info("5 AM tasks can be performed here.")
        # Add your 5 AM tasks here

    def doMarketOpen(self):               
        self.logr.info("Market has opened. Performing market open tasks.")
        json_file = self.tmpfile + "market_open_tasks.json"
        if not os.path.exists(json_file):
            data = {
                "event": "market_open",
                "datetime": datetime.now().isoformat(),
                "description": "The market is now open."
            }
            with open(json_file, "w") as f:
                json.dump(data, f, indent=4)
            self.logr.info("Market open tasks can be performed here.")
        # Add your market open tasks here

    def doPosAnalysis(self):                       
        json_file = self.tmpfile + f"pos_analysis_tasks{self.hour}.json"
        if not os.path.exists(json_file):
            data = {
                "event": "pos_analysis at hour " + str(self.hour),
                "datetime": datetime.now().isoformat(),
                "description": "Position analysis tasks."
            }
            with open(json_file, "w") as f:
                json.dump(data, f, indent=4)
            self.logr.info("Position analysis task performed at hour " + str(self.hour))
        # Add your position analysis tasks here
    def doMarketHour(self):                       
        json_file = self.tmpfile + f"market_hour_tasks{self.hour}.json"
        if not os.path.exists(json_file):
            data = {
                "event": "market_hour at hour " + str(self.hour),
                "datetime": datetime.now().isoformat(),
                "description": "Market hour tasks."
            }
            with open(json_file, "w") as f:
                json.dump(data, f, indent=4)
            self.logr.info("Market hour task performed at hour " + str(self.hour))
        # Add your market hour tasks here

    def doAlertMarketClose(self):                       
        json_file = self.tmpfile + "alert_market_close_tasks.json"
        if not os.path.exists(json_file):
            data = {
                "event": "alert_market_close at hour " + str(self.hour),
                "datetime": datetime.now().isoformat(),
                "description": "Alert for market close."
            }
            with open(json_file, "w") as f:
                json.dump(data, f, indent=4)
            self.logr.info("Alert for market close task performed at hour " + str(self.hour))
        # Add your alert for market close tasks here
