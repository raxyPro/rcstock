import json
import os
def read_api_config(cache_filename):
    api_config_path = r"c:\Users\Hp\Dropbox\AppDev\rcPro.in\app08\config\ic-api.config"
    with open(api_config_path, 'r') as f:
        config = json.load(f)
        api_key = os.path.splitext(cache_filename)[0]
        print(api_key)
        data_mode = config["apis"]["getOrder"]["dataSource"]
    return data_mode
d=read_api_config("getOrder.json")
print(d)