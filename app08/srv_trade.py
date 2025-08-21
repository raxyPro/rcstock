import srv_ic_breeze as sb
import pandas as pd



#general functions
def setBreezeKey(key):
    sb.genSaveBreezeKey("icRax",key)

def get_exp_dates():
    # This function retrieves the available expiry dates from the database or any other source
    exp_dates = ["2025-08-28", "2025-09-02", "2025-09-09"]  # Example static data
    df = pd.DataFrame(exp_dates, columns=["expiry_date"])
    return df

def make_exp_date_select(df):
    options = []
    for _, row in df.iterrows():
        options.append(f"<option value='{row['expiry_date']}'>{row['expiry_date']}</option>")
    return "<select id='expiryDate'>" + "".join(options) + "</select>"



#Option Chain

def get_option_chain(ic,expdt):
    import srv_optchn as srv_oc
    oc = srv_oc.get_option_chain_instance()
    oc.fetchOptionChain(ic, expdt )
    html=oc.getOChtml()
    
    return html

#orders -----------------------------------------------
def getOrders():

    from_date = "2025-08-13"
    to_date = "2025-08-14"


    res,df=sb.getAllOrders("Disk",from_date, to_date)
    return df


def format_orders(df):

    df.drop(columns=['parent_order_id', 'modification_number',
        'exchange_acknowledgement_date', 'SLTP_price','exchange_order_id',
        'exchange_acknowledge_number', 'initial_limit', 'intial_sltp', 'LTP',
        'limit_offset', 'mbc_flag', 'cutoff_price', 'validity_date','disclosed_quantity','cancelled_quantity','user_remark'], inplace=True)
    print(df.columns)
    colname=['oid',  'exg', 'ic', 'prd', 'act', 'typ', 'sl', 'qty','prc','valid','exp','right','stk','aprc','pqty','status','odt']

    df.columns=colname
    cols=['exp',  'ic', 'stk', 'right', 'act', 'typ','qty', 'status','action','action1']
    df['action']='Clone'
    df['action1']=''
    for i,row in df.iterrows():
        st=row['status']
        if st == 'Pending':
            df['action1'][i] = 'Cancel'    
    return df[cols]


def make_order_table(df):
    html = "<div class='w3-responsive'><table class='w3-table w3-bordered w3-striped w3-small'>"
    html += "<thead class='w3-light-grey'><tr>"
    for col in df.columns:
        html += f"<th class='w3-padding'>{col}</th>"
    html += "</tr></thead><tbody>"
    for _, row in df.iterrows():
        html += "<tr>"
        for col in df.columns:
            html += f"<td class='w3-padding'>{row[col]}</td>"
        html += "</tr>"
    html += "</tbody></table></div>"
    return html


#open Positions -----------------------------------------------
def getop():
    res,pp = sb.getPFPos("Disk")
    df = pd.DataFrame(pp['Success'])
    return df
    



def format_op(df: pd.DataFrame) -> pd.DataFrame:
        print(df.columns)
        df['strike_price'] = pd.to_numeric(df['strike_price'], errors='coerce').fillna(0)
        df['quantity'] = df['quantity'].astype(float)
        df['average_price'] = df['average_price'].astype(float)
        df['ltp'] = df['ltp'].astype(float)
        df['pl'] = (df['ltp'] - df['average_price']) * df['quantity']
        df.loc[df['action'] == 'Sell', 'pl'] *= -1
        cols = ['exchange_code', 'product_type', 'stock_code', 'expiry_date', 'right', 'strike_price', 'action', 'quantity',
                'average_price', 'ltp', 'pl']
        df = df[cols].copy()
        ncols = ['exg', 'prd', 'stock', 'exp', 'right_type', 'stk_pr', 'act', 'qqty', 'avg', 'ltp', 'pl']
        df.columns = ncols
        #save the dataframe to database

        df['exp'] = pd.to_datetime(df['exp'], errors='coerce').dt.date  # Convert to DATE
        df['stk_pr'] = pd.to_numeric(df['stk_pr'], errors='coerce')
        df['qqty'] = pd.to_numeric(df['qqty'], errors='coerce')
        df['avg'] = pd.to_numeric(df['avg'], errors='coerce')
        df['ltp'] = pd.to_numeric(df['ltp'], errors='coerce')
        df['pl'] = pd.to_numeric(df['pl'], errors='coerce').round(2)
        return df

def make_op_table(df):
    html = "<div class='w3-responsive'><table class='w3-table w3-bordered w3-striped w3-small'>"
    html += "<thead class='w3-light-grey'><tr>"
    for col in df.columns:
        html += f"<th class='w3-padding'>{col}</th>"
    html += "</tr></thead><tbody>"
    for _, row in df.iterrows():
        html += "<tr>"
        for col in df.columns:
            html += f"<td class='w3-padding'>{row[col]}</td>"
        html += "</tr>"
    html += "</tbody></table></div>"
    return html

def UpdateTradeBook():
    #this procedure reads CSV file in download folder and update into the database all the trade value
    pass
if __name__=="__main__":
    #df=getOrders()
    #print(df.head())
    html=get_option_chain()
    pass