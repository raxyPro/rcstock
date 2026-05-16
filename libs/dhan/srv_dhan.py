# @title Dhan Trade API
#https://dhanhq.co/docs/v2/annexure/
from datetime import datetime


import srv_config as ac
from dhanhq import dhanhq
import pandas as pd
import os
import json
import functools
import pandas as pd
from dhan_col_map import getcolname

def cache_to_disk(cache_filename):
    def decorator(fn):
        @functools.wraps(fn)
        def wrapper(self, *args, **kwargs):
            #making the cache file name by adding all the arguments
            args_str = "_".join(map(str, args)) if args else ""
            kwargs_str = "_".join(f"{k}={v}" for k, v in kwargs.items()) if kwargs else ""
            extra = f"_{args_str}_{kwargs_str}" if args_str or kwargs_str else ""
            cache_file = os.path.join(self.cache_dir, f"{cache_filename}{extra}")
            #print("cache file:", cache_file)
            """
            #15-Apr-26
            #commented this code means all files will be saved
            try:
                if os.path.exists(cache_file) and os.path.getsize(cache_file) > 0:
                    with open(cache_file, "r") as f:
                        data = json.load(f)
                    print("cache file read")
                    return data
            except (FileNotFoundError, json.JSONDecodeError):
                pass  # proceed to call the function if cache read fails
            """
            result = fn(self, *args, **kwargs)
            print(*args, **kwargs)
            #print("file written to disk")
            with open(cache_file, "w") as f:
                json.dump(result, f)
            return result
        return wrapper
    return decorator

class DhanTradeAPI:
    def __init__(self):
        client_id = "1105636174"
        access_token=ac.getDhanAccessToken()        
        self.dhan = dhanhq(client_id, access_token)
        self.cache_dir = ac.data_dir  +"api-data\\dhan" # Directory to store cache files
        print(self.cache_dir)

        PrintHelp=False
        if PrintHelp:
            from contextlib import redirect_stdout
            with open("dhan_help.txt", "w") as f:
                with redirect_stdout(f):
                    help(self.dhan)

    def test(self):
        return "test 123"

    def dict2df(self,dd):
        # Safety check
        if not dd or 'data' not in dd or not dd['data']:
            print("No order data found")
            return pd.DataFrame()

        df = pd.DataFrame(dd['data'])
        df.columns = getcolname(df.columns)
        
        # Optional: print nicely
        
        return df
    
    @cache_to_disk("dhan_trades.json")
    def get_trades(self,fdt,tdt,page):        
        #self.dhan.get_trade_book()
        return self.dhan.get_trade_history(fdt, tdt,page)

    def get_all_trades(self, fdt, tdt, start_page=0, max_pages=500):
        """
        Fetch and consolidate paginated trade history.

        Continues from `start_page` until the API returns an empty/missing `data`
        field (or until `max_pages` is reached).

        Returns a single response dict with `data` consolidated across pages.
        """
        page = int(start_page)
        max_pages = int(max_pages)
        if max_pages <= 0:
            raise ValueError("max_pages must be > 0")

        consolidated = None
        all_rows = []

        for _ in range(max_pages):
            resp = self.get_trades(fdt, tdt, page)
            if not isinstance(resp, dict):
                break

            if consolidated is None:
                consolidated = dict(resp)

            status = resp.get("status")
            if status and status != "success":
                return {
                    "status": status,
                    "remarks": resp.get("remarks", ""),
                    "data": all_rows,
                    "failed_page": page,
                }

            rows = resp.get("data")
            if not rows:
                break

            all_rows.extend(rows)
            page += 1

        if consolidated is None:
            return {"status": "error", "remarks": "No response", "data": []}

        consolidated["data"] = all_rows
        consolidated["page_from"] = start_page
        consolidated["pages_fetched"] = page - int(start_page)
        return consolidated
    def updateTrades2DB(self, fdt, tdt):
        import srv_mysql as aq
        conn = aq.getConn()
        csv_to_db_map={
            'cid': 'cid',
            'oid': 'oid',
            'eoid': 'oref',
            'exchangeTradeId': 'exgtrdid',            
            'side': 'side',
            'seg': 'seg',
            'prd': 'prd',
            'otype': 'otype',
            'customSymbol': 'customSymbol',
            'sec_id': 'sec_id',
            'tradeQuantity': 'trdqty',
            'tradedPrice': 'trdprc',
            'isin': 'isin',
            'instrument': 'instrument',
            'sebiTax': 'sebitax',
            'stt': 'stt',
            'brokerageCharges': 'brokerageCharges',
            'serviceTax': 'serviceTax',
            'exchangeTransactionCharges': 'exchangeTransactionCharges',
            'stampDuty': 'stampDuty',
            'created_at': 'created_at',
            'updated_at': 'updated_at',
            'exch_time': 'exch_time',
            'expiry': 'expiry',
            'opt_type': 'opt_type',
            'strike': 'strike',
        }
        #fetching trades
        trades = self.get_all_trades(fdt, tdt, start_page=0)
        df = self.dict2df(trades)
        #saving to csv
        for index, row in df.iterrows():
            oref=row['oid']
            act=row['side']
            seg=""
            





    @cache_to_disk("dhan_ledgers.json")
    def get_ledgers(self):        
        return self.dhan.ledger_report("2026-04-01", "2026-04-30")
    @cache_to_disk("positions_cache.json")
    def get_positions(self):
        return self.dhan.get_positions()
    def get_positions_df(self,dd):
        
        df=self.dict2df(dd)
        """
        cols=['cid', 'sym', 'sec_id', 'postype', 'seg', 'prd', 'buyAvg', 'costPrice',
       'buyQty', 'sellAvg', 'sellQty', 'netQty', 'realizedProfit', 'unrelpl',
       'rbiReferenceRate', 'multiplier', 'carryForwardBuyQty',
       'carryForwardSellQty', 'carryForwardBuyValue', 'carryForwardSellValue',
       'dayBuyQty', 'daySellQty', 'dayBuyValue', 'daySellValue', 'expiry',
       'opt_type', 'strike', 'cross_ccy']
       """
        pos_cols=['cid', 'sym', 'sec_id', 'postype', 'seg', 'prd','netQty','costPrice','unrelpl','costPrice']
        
        return df[pos_cols]

    @cache_to_disk("order_cache.json")
    def get_order_list(self):
        dd = self.dhan.get_order_list()
        return dd
    def get_order_list_df(self,dd):
        
        df=self.dict2df(dd)
        """
        Index(['cid', 'oid', 'eoid', 'corr_id', 'status', 'side', 'seg', 'prd',
       'otype', 'vadt', 'sym', 'sec_id', 'qty', 'disc_qty', 'price', 'trigger',
       'amo', 'target', 'sl', 'leg', 'created_at', 'updated_at', 'exch_time',
       'expiry', 'opt_type', 'strike', 'err_code', 'err_msg', 'algo_id',
       'rem_qty', 'avg_price', 'filled_qty'],
        dtype='object')
        """
        order_cols=['oid',  'status', 'side',  'prd','otype', 'vadt', 'sym', 'sec_id', 'qty',  'price', 'target', 'sl', 'leg', 'created_at', 'avg_price', 'filled_qty']
        
        return df[order_cols]

    @cache_to_disk("holdings_cache.json")
    def get_holdings(self):
        return self.dhan.get_holdings()
    
    @cache_to_disk("expiry_dates.json")
    def get_expiry_dates(self,under_security_id, under_exchange_segment):
        print(type(under_security_id), type(under_exchange_segment))
        exp_list=self.dhan.expiry_list(int(under_security_id), under_exchange_segment)
        #print(dd)
        return exp_list
# Placing Order
    def placeOrderCashEquity(self, order_params):
        """
        {
            "dhanClientId":"1000000003",
            "correlationId":"123abc678",
            "transactionType":"BUY",
            "exchangeSegment":"NSE_EQ",
            "productType":"INTRADAY",
            "orderType":"MARKET",
            "validity":"DAY",
            "securityId":"11536",
            "quantity":"5",
            "disclosedQuantity":"",
            "price":"",
            "triggerPrice":"",
            "afterMarketOrder":false,
            "amoTime":""
        }
        """
        return self.dhan.place_order(order_params)

#----------Data API
# 
#     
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
print(__name__)

if __name__ == "__main__":
    # Example usage

    dhan1 = DhanTradeAPI()

    print("Open Positions at Dhan:", datetime.now())
    dd=dhan1.get_positions()
    df=dhan1.get_positions_df(dd)
    print(df)

    print("Holdings at Dhan:", datetime.now())
    dd=dhan1.get_holdings()
    df=dhan1.dict2df(dd)
    print(df)
    
    print("Orders at Dhan:", datetime.now())
    dd=dhan1.get_order_list()
    if (dd['data']):
        df=dhan1.get_order_list_df(dd)
        print(df)
    else:
        print("No order data found")
    #df=dhan1.get_order_list_df(dd)
    #print(df.columns)
    #print(df.iloc[0].to_string())        
    #print(df.query("status=='TRADED'"))

    print("Trades at Dhan:", datetime.now())
    trades = dhan1.get_all_trades("2026-04-17", "2026-04-17", start_page=0)
    #print(trades)
    df=dhan1.dict2df(trades)
    #print(df.iloc[0].to_string())
    print(df)

    print("Ledgers at Dhan:", datetime.now())
    ledgers = dhan1.get_ledgers()
    df=dhan1.dict2df(ledgers)
    print(df.sort_values(by='voucherdate', ascending=True))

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

    #id=dhan1.getEquityID("RELIANCE")
    #print(id)
    #exp=dhan1.get_expiry_dates(id, "NSE_EQ")
    #print(exp)
    #exp=dhan1.get_expiry_dates(13, "IDX_I")
    #print(exp)
