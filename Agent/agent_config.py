# You can define a module-level variable here

import os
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
#print(pc)
config={}
if pc=="AMD5JC":
    config={
        'datafiles': 'C:\\Users\\rcpro\\OneDrive\\Data\\',
        'mysqlcon':{'host':'localhost','user':'rax','password':'512','database':'stockdata','port':3306},
    }        
    temp_dir=config['datafiles'] + "\\temp\\"
if pc=="I5HP-LP":
    config={
        'datafiles': 'C:\\Users\\Hp\\ramsc-od\\OneDrive\\Data\\',
        'mysqlcon':{'host':'localhost','user':'rax','password':'512','database':'stockdata','port':3306},
        'mysqlcon-live':{'host':'localhost','user':'rcprhkdi_rax','password':'rcPro2025$','database':'rcprhkdi_rcpro','port':3310}
    }
elif pc=="SERVER270.WEB-HOSTING.COM":
    config={
        'datafiles': '/home/rcprhkdi/data/',
        'mysqlcon':{'host':'localhost','user':'rcprhkdi_rax','password':'rcPro2025$','database':'rcprhkdi_rcpro','port':3306}
    }
    #these lines for pandas to load properly in web hosting server

data_dir=config['datafiles']
temp_dir=config['datafiles'] + "temp\\"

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
    # List of market holidays in 2025 (format: 'YYYY-MM-DD')
    holidays_2025 = {
        '2025-02-26', '2025-03-14', '2025-03-31', '2025-04-10',
        '2025-04-14', '2025-04-18', '2025-05-01', '2025-08-15',
        '2025-08-27', '2025-10-02', '2025-10-21', '2025-10-22',
        '2025-11-05', '2025-12-25'
    }

    def is_trading_day(dt):
        if dt.weekday() >= 5:
            return False
        if dt.strftime('%Y-%m-%d') in holidays_2025:
            return False
        return True

    def getTradnigDays():
        trading_days = []
        start = date(2025, 1, 1)
        today = datetime.now().date()
        current = start
        while current <= today:
            if is_trading_day(current):
                #print(current)
                trading_days.append(current)
            current += timedelta(days=1)
        return trading_days
    trading_days = getTradnigDays()
    return trading_days
def start_tracker(msg):
    start_time = datetime.now()
    print(msg, start_time)
    return start_time

def end_tracker(start_time,msg):
    end_time = datetime.now()
    print(msg, end_time - start_time)
    return end_time

streamlit_custom_css = """
<style>
.block-container {
    padding-top:1.8rem!important;
}
header[data-testid="stHeader"] {
    height:2.5rem;
    min-height:2.5rem;
    padding:0 0.5rem;
}
.st-emotion-cache-18ni7ap {
    padding-top:0.5rem;
    padding-bottom:0.5rem;
}
.st-emotion-cache-10trblm { /* Streamlit h1 header */
    font-size: 1.5rem !important;
}
</style>
"""

if __name__ == "__main__":
    #get_config()
    #testmscon()
    t=getTradnigRange()
    p=data_dir + "nseFiles/2025"
    records = []
    for d in t:
        date_str = d.strftime("%Y%m%d")
        files = [
            f"BhavCopy_NSE_FO_0_0_0_{date_str}_F_0000.csv.zip",
            f"BhavCopy_NSE_CM_0_0_0_{date_str}_F_0000.csv.zip",
            f"BhavCopy_BSE_CM_0_0_0_{date_str}_F_0000.csv"
        ]
        exists = []
        for fname in files:
            fpath = Path(p) / fname
            exists.append("Yes" if fpath.exists() else "No")
        records.append({
            "date": d,
            "nse_fo": exists[0],
            "nse_cm": exists[1],
            "bse_cm": exists[2]
        })
    pd.set_option("display.max_columns", None)
    pd.set_option("display.max_rows", None)
    df = pd.DataFrame(records)
    # Filter for August 2025 only
    df_aug_2025 = df[(df['date'] >= date(2025, 9, 1)) & (df['date'] <= date(2025, 9, 30))]
    print(df_aug_2025)
    