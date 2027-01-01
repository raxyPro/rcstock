# You can define a module-level variable here
import os, json
import srv_env  # loads rcstock/.env
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
from datetime import datetime, timedelta

from pathlib import Path

# Get the user's home directory
home_dir = Path.home()
download_folder=home_dir / "Downloads/"

# Create the full path to the Downloads folder
downloads_folder = home_dir / "Downloads"

temp_dir = "This is a shared variable"

import platform
from datetime import date
import pandas as pd
pc=platform.node().upper()
print(pc)
config={}
if pc=="AMD5JC":
    config={
        'datafiles': 'C:\\Users\\rcpro\\OneDrive\\Data\\',
        'mysqlcon':{'host':'127.0.0.1','user':'raxst','password':srv_env.get('DB_PASS'),'database':'stockdata','port':3306},
    }            
if pc=="I5HP-LP":
    config={
        'datafiles': 'C:\\Users\\Hp\\ramsc-od\\OneDrive\\Data\\',
        'mysqlcon':{'host':'127.0.0.1','user':'raxst','password':srv_env.get('DB_PASS'),'database':'stockdata','port':3306},
        'mysqlcon-live':{'host':'127.0.0.1','user':'rcprhkdi_rax','password':srv_env.get('LIVE_DB_PASS'),'database':'rcprhkdi_rcpro','port':3310}
    }
if pc=="VPS-CLOUDPANEL-0889":
    config={
        'datafiles': '/home/rcprhkdi/data/',
        'mysqlcon':{'host':'127.0.0.1','user':'rcprhkdi_rax','password':srv_env.get('LIVE_DB_PASS'),'database':'rcprhkdi_rcpro','port':3306}
    }
elif pc=="SERVER270.WEB-HOSTING.COM":
    config={
        'datafiles': '/home/rcprhkdi/data/',
        'mysqlcon':{'host':'127.0.0.1','user':'rcprhkdi_rax','password':srv_env.get('LIVE_DB_PASS'),'database':'rcprhkdi_rcpro','port':3306}
    }
    #these lines for pandas to load properly in web hosting server
data_dir=config['datafiles']
temp_dir=config['datafiles'] + "temp\\"
libs_path=os.path.dirname(__file__)

def getTradeDates():


    # List of market holidays in 2025 (format: 'YYYY-MM-DD')
    holidays_2025 = {
        '2025-02-26': 'Mahashivratri',
        '2025-03-14': 'Holi',
        '2025-03-31': 'Id-Ul-Fitr (Ramadan Eid)',
        '2025-04-10': 'Shri Mahavir Jayanti',
        '2025-04-14': 'Dr. Baba Saheb Ambedkar Jayanti',
        '2025-04-18': 'Good Friday',
        '2025-05-01': 'Maharashtra Day',
        '2025-08-15': 'Independence Day / Parsi New Year',
        '2025-08-27': 'Shri Ganesh Chaturthi',
        '2025-10-02': 'Mahatma Gandhi Jayanti/Dussehra',
        '2025-10-21': 'Diwali Laxmi Pujan',
        '2025-10-22': 'Balipratipada',
        '2025-11-05': 'Prakash Gurpurb Sri Guru Nanak Dev',
        '2025-12-25': 'Christmas'
    }

    def get_prev_trade_date(ref_date):
        while True:
            ref_date -= timedelta(days=1)
            if ref_date.weekday() >= 5:  # Saturday or Sunday
                continue
            if ref_date.strftime('%Y-%m-%d') in holidays_2025:
                continue
            return ref_date

    today = datetime.now()
    trade_date = today

    # Find latest trade date
    while True:
        if trade_date.weekday() == 5:  # Saturday
            trade_date -= timedelta(days=1)
        elif trade_date.weekday() == 6:  # Sunday
            trade_date -= timedelta(days=2)
        elif trade_date.strftime('%Y-%m-%d') in holidays_2025:
            trade_date -= timedelta(days=1)
        else:
            break

    prev_trade_date = get_prev_trade_date(trade_date)

    return trade_date, prev_trade_date


def getTradnigRange():
    from datetime import date, datetime, timedelta

    # Market holidays with names (keep 2025 names blank as requested)
    holidays_2025 = {
        '2025-02-26': '',
        '2025-03-14': '',
        '2025-03-31': '',
        '2025-04-10': '',
        '2025-04-14': '',
        '2025-04-18': '',
        '2025-05-01': '',
        '2025-08-15': '',
        '2025-08-27': '',
        '2025-10-02': 'ahatma Gandhi Jayanti',
        '2025-10-21': '',
        '2025-10-22': '',
        '2025-11-05': '',
        '2025-12-25': 'Christmas',
    }

    holidays_2026 = {
        '2026-01-15': 'Municipal Corporation Election - Maharashtra',
        '2026-01-26': 'Republic Day',
        '2026-03-03': 'Holi',
        '2026-03-26': 'Shri Ram Navami',
        '2026-03-31': 'Shri Mahavir Jayanti',
        '2026-04-03': 'Good Friday',
        '2026-04-14': 'Dr. Baba Saheb Ambedkar Jayanti',
        '2026-05-01': 'Maharashtra Day',
        '2026-05-28': 'Bakri Id',
        '2026-06-26': 'Muharram',
        '2026-09-14': 'Ganesh Chaturthi',
        '2026-10-02': 'Mahatma Gandhi Jayanti',
        '2026-10-20': 'Dussehra',
        '2026-11-10': 'Diwali-Balipratipada',
        '2026-11-24': 'Prakash Gurpurb Sri Guru Nanak Dev',
        '2026-12-25': 'Christmas',
    }

    # Merge both years into one lookup
    holidays = {}
    holidays.update(holidays_2025)
    holidays.update(holidays_2026)

    def is_trading_day(dt: date) -> bool:
        # Saturday/Sunday
        if dt.weekday() >= 5:
            return False
        # Holiday (either 2025 or 2026)
        if dt.strftime('%Y-%m-%d') in holidays:
            return False
        return True

    def getTradnigDays() -> list[date]:
        trading_days = []
        start = date(2025, 1, 1)
        today = datetime.now().date()
        current = start
        while current <= today:
            if is_trading_day(current):
                trading_days.append(current)
            current += timedelta(days=1)
        return trading_days

    return getTradnigDays()

def start_tracker(msg):
    start_time = datetime.now()
    print(msg, start_time)
    return start_time

def end_tracker(start_time,msg):
    end_time = datetime.now()
    print(msg, end_time - start_time)
    return end_time

def getDhanAccessToken():    
    path=__file__.replace("srv_config.py","config\\libs.config")
    with open(path, 'r') as f:
        data = json.load(f)
    return data['dhan_access_token']

if __name__ == "__main__":
    #get_config()
    #testmscon()
    pass