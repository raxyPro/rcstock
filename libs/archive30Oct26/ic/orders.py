import pandas as pd, numpy as np

from ic import ic_key
from ic.positions import map_pos_col

from ic import ic_key
isec = ic_key.getBreezeKey("icRax")

order_col_map={
    'order_id':'oid',
    'exchange_order_id':'exg_oid',
    'action':'act',
    'quantity':'qty',
    'stock_code': 'ic_sym',
    'expiry_date': 'expdt',
    'strike_price': 'stk',
    'product_type': 'prd',
    'exchange_code': 'exg',
    'order_type':'otyp',
}

def map_order_col(col):
    rcol=[]
    for c in col:
        if c in order_col_map:
            new = order_col_map[c]
            rcol.append(new)
        else:
           rcol.append(c)
    return rcol

def getOrderBookDF(dd):
    df = pd.DataFrame(dd['Success'])

    cols_to_drop = [
        'cancelled_quantity', 'pending_quantity', 'exchange_acknowledgement_date', 
        'exchange_acknowledge_number','disclosed_quantity','modification_number','SLTP_price',
        'initial_limit','stoploss','user_remark','parent_order_id',
        'intial_sltp', 'trigger_price', 'validity_date', 'limit_offset', 'mbc_flag', 'cutoff_price'    ]

    df.drop(columns=[c for c in cols_to_drop if c in df.columns], inplace=True)

    
    df.columns = map_order_col(df.columns)

    
    # numeric conversion first
    cols_to_num = ['stk', 'qty', 'avg', 'ltp']
    for c in cols_to_num:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors='coerce')

    # normalize action
    df['act'] = df['act'].astype(str).str.strip().str.lower()

    # contract text
    df['cont'] = (
        df['ic_sym'].astype(str) + "|" +
        df['expdt'].astype(str) + "|" +
        df['stk'].astype(str) + "|" +
        df['right'].astype(str) + "|" +
        df['qty'].astype(str)
    )

    # force qty positive for PL calculation
    q = df['qty'].abs()

    
    return df

def getallOrders(from_date, to_date):

    print(from_date, to_date)
    nse_orders = isec.get_order_list(exchange_code="NSE",from_date=f"{from_date}T00:00:00.000Z",to_date=f"{to_date}T23:59:59.000Z")
    print(nse_orders)
    # Fetch orders for NFO
    nfo_orders = isec.get_order_list(        exchange_code="NFO",from_date=f"{from_date}T00:00:00.000Z",to_date=f"{to_date}T23:59:59.000Z")
    print(nfo_orders)
    # Save both orders to file
    data_to_send = {"nse_orders": nse_orders, "nfo_orders": nfo_orders}
    return  data_to_send
