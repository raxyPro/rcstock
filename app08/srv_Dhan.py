# @title Dhan Trade API
#https://dhanhq.co/docs/v2/annexure/

from dhanhq import dhanhq
import pandas as pd
import os
import json
import functools



def cache_to_disk(cache_filename):
    def decorator(fn):
        @functools.wraps(fn)
        def wrapper(self, *args, **kwargs):
            #making the cache file name by adding all the arguments
            args_str = "_".join(map(str, args)) if args else ""
            kwargs_str = "_".join(f"{k}={v}" for k, v in kwargs.items()) if kwargs else ""
            extra = f"_{args_str}_{kwargs_str}" if args_str or kwargs_str else ""
            cache_file = os.path.join(self.cache_dir, f"{cache_filename}{extra}")
            print("cache file:", cache_file)
            try:
                if os.path.exists(cache_file) and os.path.getsize(cache_file) > 0:
                    with open(cache_file, "r") as f:
                        data = json.load(f)
                    print("cache file read")
                    return data
            except (FileNotFoundError, json.JSONDecodeError):
                pass  # proceed to call the function if cache read fails

            result = fn(self, *args, **kwargs)
            print(*args, **kwargs)
            print("file written to disk")
            with open(cache_file, "w") as f:
                json.dump(result, f)
            return result
        return wrapper
    return decorator

class DhanTradeAPI:
    def __init__(self):
        access_token="eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzUxMiJ9.eyJpc3MiOiJkaGFuIiwicGFydG5lcklkIjoiIiwiZXhwIjoxNzU4MTgxOTI1LCJ0b2tlbkNvbnN1bWVyVHlwZSI6IlNFTEYiLCJ3ZWJob29rVXJsIjoiIiwiZGhhbkNsaWVudElkIjoiMTEwNTYzNjE3NCJ9.zIMjJzw9xCCKfwONkpqn7-lJxdfmoQ16rcXHfcz4UnoLMtHAI9lLCOlnqKcmuGUDYRtAYRwKBcbrduU4mnLkkw"
        client_id = "1105636174"
        self.client_id = client_id
        self.access_token = access_token
        self.dhan = dhanhq(client_id, access_token)
        self.cache_dir = "C:\\Users\\Hp\\Dropbox\\raxData\\dhan\\cache\\"

    def test(self):
        return "test 123"

    @cache_to_disk("positions_cache.json")
    def get_positions(self):
        return self.dhan.get_positions()

    @cache_to_disk("order_cache.json")
    def get_order_list(self):
        return self.dhan.get_order_list()

    @cache_to_disk("holdings_cache.json")
    def get_holdings(self):
        return self.dhan.get_holdings()
    
    @cache_to_disk("expiry_dates.json")
    def get_expiry_dates(self,under_security_id, under_exchange_segment):
        print(type(under_security_id), type(under_exchange_segment))
        exp_list=self.dhan.expiry_list(int(under_security_id), under_exchange_segment)
        #print(dd)
        return exp_list

    
    def option_chain(self, under_security_id, under_exchange_segment, expiry):
        return self.dhan.option_chain(under_security_id, under_exchange_segment, expiry)

    def getIndexID(self, sym):
        list_type = "compact"  # default to compact
        df = pd.read_csv(f"C:\\Users\\Hp\\Dropbox\\AppDev\\data\\api-scrip-master_{list_type}.csv", low_memory=False)
        fl = (df['SEM_INSTRUMENT_NAME'] == 'INDEX') & (df['SEM_TRADING_SYMBOL'] == sym) & (df['SEM_EXM_EXCH_ID'] == 'NSE')
        secID = df[fl]['SEM_SMST_SECURITY_ID'].iloc[0]
        return secID

    def getEquityID(self, sym):
        list_type = "compact"  # default to compact
        df = pd.read_csv(f"C:\\Users\\Hp\\Dropbox\\AppDev\\data\\api-scrip-master_{list_type}.csv", low_memory=False)
        fl = (df['SEM_INSTRUMENT_NAME'] == 'EQUITY') & (df['SEM_TRADING_SYMBOL'] == sym) & (df['SEM_EXM_EXCH_ID'] == 'NSE')
        secID = df[fl]['SEM_SMST_SECURITY_ID'].iloc[0]
        return secID

        
    def fetch_security_list(self, list_type):
        #saving files to disk
        list_type="compact" # default to compact
        # Validate the list_type parameter
        if list_type not in ["compact", "full"]:
            raise ValueError("Invalid list type. Use 'compact' or 'full'.")
        df=self.dhan.fetch_security_list(list_type)
        if df is not None:
            df.to_csv(f"C:\\Users\\Hp\\Dropbox\\AppDev\\data\\api-scrip-master_{list_type}.csv", index=False)
        return df

    def code_repo():

        """
        
        data = dhan.historical_daily_data(
            security_id=57507,
            exchange_segment='NSE_FNO',
            instrument_type='FUTSTK',
            expiry_code=0,
            from_date='2025-04-01',
            to_date='2025-05-21'
        )
"""
def test():
    return "test"
if __name__ == "__main__":
    # Example usage
    dhan1 = DhanTradeAPI()

    #pp=dhan1.get_order_list()
    #print(pp)
    #oo=dhan1.get_order_list()
    #hh=dhan1.get_holdings()

    #el=dhan1.get_expiry_dates(
    #    under_security_id=13,                       # Nifty
    #    under_exchange_segment="IDX_I"
    #)
    #oc=dhan1.option_chain(under_security_id=13,                       # Nifty
    #    under_exchange_segment="IDX_I",
    #    expiry="2025-05-29"
    #)
    #df_sym=dhan1.fetch_security_list("compact")
    #print(df_sym.head())

    id=dhan1.getEquityID("RELIANCE")
    print(id)
    exp=dhan1.get_expiry_dates(id, "NSE_EQ")
    print(exp)
    exp=dhan1.get_expiry_dates(13, "IDX_I")
    print(exp)