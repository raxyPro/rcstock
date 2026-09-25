from datetime import datetime
import os

def saveJson(cont, data):
    import srv_config as ac
    op_file_path = ac.temp_dir + rf'ic\{cont}_quote.json'
    with open(op_file_path, "w", encoding="utf-8") as f:
        f.write(str(data))

def jsonExists(cont):
    import srv_config as ac
    op_file_path = ac.temp_dir + rf'ic\{cont}_quote.json'
    if file_latest(op_file_path):
        with open(op_file_path, "r", encoding="utf-8") as f:
            data = f.read()
            return eval(data)
        
    else:
        return None


import os
from datetime import datetime

# Populate your NSE/BSE holiday dates here in 'YYYY-MM-DD' format

def file_latest(op_file_path):
    """
    Determines if a structural data file is valid/latest based on the current day's context:
    - Trading Days: Must be from today AND updated after 4:00 PM.
    - Weekends/Holidays: Valid if it was generated anytime today.
    """
    TRADING_HOLIDAYS = [
    "2026-01-26",  # Republic Day (Example)
    "2026-03-06",  # Holi (Example)
    "2026-04-03",  # Good Friday (Example)
    "2026-05-01",  # Maharashtra Day (Example)
    # Add your explicit holiday dates here
]

    if not os.path.exists(op_file_path):
        return False

    now = datetime.now()
    today_date_str = now.strftime('%Y-%m-%d')
    
    # 1. Determine if today is a Non-Trading Day (Weekend or Explicit Holiday)
    is_weekend = now.weekday() in (5, 6)  # 5 = Saturday, 6 = Sunday
    is_holiday = today_date_str in TRADING_HOLIDAYS
    is_non_trading_day = is_weekend or is_holiday

    # 2. Get file modification time
    file_time = datetime.fromtimestamp(os.path.getmtime(op_file_path))
    
    # 3. Apply context-aware validation logic
    if file_time.date() == now.date():
        if is_non_trading_day:
            # If it's a weekend or trading holiday, any file generated today is fresh
            return True
        else:
            # Standard trading day: Must be generated post-market closure processing
            after_4pm = now.replace(hour=16, minute=0, second=0, microsecond=0)
            return file_time > after_4pm

    return False