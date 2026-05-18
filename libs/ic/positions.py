import pandas as pd,numpy as np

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
    