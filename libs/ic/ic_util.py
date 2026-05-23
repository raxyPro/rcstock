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


def file_latest(op_file_path):
    now = datetime.now()

    market_open  = now.replace(hour=9,  minute=15, second=0, microsecond=0)
    market_close = now.replace(hour=15, minute=30, second=0, microsecond=0)
    after_4pm    = now.replace(hour=16, minute=0, second=0, microsecond=0)
    file_exists= os.path.exists(op_file_path)
    if not file_exists:
        return False
    # FIXED: Added missing closing parenthesis at the end
    file_time = datetime.fromtimestamp(os.path.getmtime(op_file_path))

    # Condition: file must be from today AND saved after 4 PM
    # FIXED: Changed _now.date() to now.date()
    file_valid = (
        file_exists and
        file_time.date() == now.date() and
        file_time > after_4pm
    )
    return file_valid