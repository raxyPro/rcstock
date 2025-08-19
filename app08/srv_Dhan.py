# @title Dhan Trade API

from dhanhq import dhanhq
import pandas as pd
class DhanTradeAPI:
    def __init__(self):
        access_token="eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzUxMiJ9.eyJpc3MiOiJkaGFuIiwicGFydG5lcklkIjoiIiwiZXhwIjoxNzU4MTgxOTI1LCJ0b2tlbkNvbnN1bWVyVHlwZSI6IlNFTEYiLCJ3ZWJob29rVXJsIjoiIiwiZGhhbkNsaWVudElkIjoiMTEwNTYzNjE3NCJ9.zIMjJzw9xCCKfwONkpqn7-lJxdfmoQ16rcXHfcz4UnoLMtHAI9lLCOlnqKcmuGUDYRtAYRwKBcbrduU4mnLkkw"
        client_id = "1105636174"
        self.client_id = client_id
        self.access_token = access_token
        self.dhan = dhanhq(client_id, access_token)

    def get_positions(self):
        return self.dhan.get_positions()

    def get_order_list(self):
        return self.dhan.get_order_list()

    def get_holdings(self):
        return self.dhan.get_holdings()

    def expiry_list(self, under_security_id, under_exchange_segment):
        return self.dhan.expiry_list(under_security_id, under_exchange_segment)

    def option_chain(self, under_security_id, under_exchange_segment, expiry):
        return self.dhan.option_chain(under_security_id, under_exchange_segment, expiry)
    
    def getEquityID(self, sym):
        df=pd.read_csv(r"C:\raxData\dhanhq\api-scrip-master.csv",low_memory=False)
        secID=df.query(f"SEM_EXM_EXCH_ID =='NSE' and SEM_TRADING_SYMBOL=='{sym}' and SEM_INSTRUMENT_NAME=='EQUITY'")['SEM_SMST_SECURITY_ID'].iloc[0]        
        return secID

        return security_id
    def fetch_security_list(self, list_type):
        list_type="compact" # default to compact
        # Validate the list_type parameter
        if list_type not in ["compact", "full"]:
            raise ValueError("Invalid list type. Use 'compact' or 'full'.")
        return self.dhan.fetch_security_list(list_type)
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



    pp=dhan1.get_positions()
    oo=dhan1.get_order_list()
    hh=dhan1.get_holdings()

    #el=dhan1.expiry_list(
    #    under_security_id=13,                       # Nifty
    #    under_exchange_segment="IDX_I"
    #)
    #oc=dhan1.option_chain(under_security_id=13,                       # Nifty
    #    under_exchange_segment="IDX_I",
    #    expiry="2025-05-29"
    #)
    #df_sym=dhan1.fetch_security_list("compact")