import datetime
from importlib.resources import path
import os
from sys import path

import pandas as pd,numpy as np
from datetime import datetime

pos_col_map={'segment': 'seg',
             'product_type': 'prd',
             'exchange_code': 'exg',
             'stock_code': 'ic_sym',
             'expiry_date': 'expdt',
             'strike_price': 'stk',
             'right': 'right',
             'action': 'act',
             'quantity': 'qty',
             'average_price': 'avg',
             'settlement_id': 'stlcode',
             'margin_amount': 'margin',
             'ltp': 'ltp',
             'price': 'prc',
             'stock_index_indicator': 'si_ind',
             'cover_quantity': 'cov_qty',
             'stoploss_trigger': 'sl_trig',
             'stoploss': 'sl',
             'take_profit': 'tp',
             'available_margin': 'av_margin',
             'squareoff_mode': 'sqf_mode',
             'mtf_sell_quantity': 'mtf_sqty',
             'mtf_net_amount_payable': 'mtf_nap',
             'mtf_expiry_date': 'mtf_edt'
            }

def map_pos_col(col):
    rcol=[]
    for c in col:
        if c in pos_col_map:
            new = pos_col_map[c]
            rcol.append(new)
        else:
           rcol.append(c)
    return rcol


def getPFPosDF(dd):
    df = pd.DataFrame(dd['Success'])
    df.columns = map_pos_col(df.columns)


    cols_to_drop = [
        'price', 'order_segment_code', 'underlying', 'pledge_status', 'order_id',
        'cover_order_executed_quantity', 'cover_order_flow', 'settlement_id',
        'margin_amount', 'stoploss_trigger', 'cover_quantity',
        'stock_index_indicator', 'mtf_expiry_date', 'take_profit', 'stoploss',
        'available_margin', 'mtf_net_amount_payable', 'mtf_sell_quantity',
        'squareoff_mode'
    ]


    df.drop(columns=[c for c in cols_to_drop if c in df.columns], inplace=True)


    # rename properly
    df.rename(columns={'pnl': 'pl'}, inplace=True)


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


    # long/buy position => (ltp - avg) * qty
    # short/sell position => (avg - ltp) * qty
    df['pl_calc'] = np.where(
        df['act'].eq('buy'),
        (df['ltp'] - df['avg']) * q,
        (df['avg'] - df['ltp']) * q
    )
    return df

from datetime import datetime
import os
import pandas as pd
import time  # Imported to handle the execution timer

def getPFPosDF_fromCSV(isec):
    import srv_config as ac
    
    t0 = time.time()  # Start the timer so your print statement doesn't crash
    op_file_path = ac.temp_dir + r'ic\ic_open_pos.csv'
    fetch_op = False
    
    if not os.path.exists(op_file_path):
        print(f"Open position CSV not found at {op_file_path}")
        fetch_op = True
    else:
        now = datetime.now()

        market_open  = now.replace(hour=9,  minute=15, second=0, microsecond=0)
        market_close = now.replace(hour=15, minute=30, second=0, microsecond=0)
        after_4pm    = now.replace(hour=16, minute=0, second=0, microsecond=0)
        
        # FIXED: Added missing closing parenthesis at the end
        file_time = datetime.fromtimestamp(os.path.getmtime(op_file_path))

        # Condition: file must be from today AND saved after 4 PM
        # FIXED: Changed _now.date() to now.date()
        file_valid = (
            file_time.date() == now.date() and
            file_time > after_4pm
        )

        if file_valid:
            # FIXED: Used time.time() - t0 for the elapsed seconds calculation
            print(f"[{time.time() - t0:.1f}s] "
                  f"Using cached open_pos.csv (saved at {file_time:%H:%M:%S})")
        else:
            # If the file exists but isn't valid (e.g., from yesterday), we need to fetch fresh data
            fetch_op = True
        
    if fetch_op:
        print("Fetching open positions from ICICI...")
        pp = isec.get_portfolio_positions()
        # Note: Ensure getPFPosDF(pp) is defined elsewhere in your code and handles saving the CSV!
        df=getPFPosDF(pp)
        df.to_csv(op_file_path, index=False)
        print(f"[{time.time() - t0:.1f}s] Open positions fetched and saved to {op_file_path}")

    df = pd.read_csv(op_file_path)
    return df  # Added return statement so you actually get the dataframe back