import srv_ic_breeze as sb
import pandas as pd
import importlib
importlib.reload(sb)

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

    from_date = "2025-08-21"
    to_date = "2025-08-21"


    data=sb.getAllOrders(from_date, to_date)
    #print(type(data))
    
    df1 = pd.DataFrame(data['nse_orders']['Success'])
    df2 = pd.DataFrame(data['nfo_orders']['Success'])
    df = pd.concat([df1, df2], ignore_index=True)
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
    pp = sb.getPFPos()
    df = pd.DataFrame(pp['Success'])
    return df

def getStrategy(contract):
    # Implement your strategy logic here
    df = pd.read_csv("config/open_position_map.csv")
    strategy = df.loc[df['contract'] == contract, 'strategy'].values
    return strategy[0] if strategy.size > 0 else ""

def format_op(df):
        new_rows = []
        for _, row in df.iterrows():
            # Convert and clean up individual fields
            sp = pd.to_numeric(row['strike_price'], errors='coerce')
            if pd.isna(sp):
                sp = 0

            qty = float(row['quantity'])
            avg_price = float(row['average_price'])
            ltp = float(row['ltp'])
            profit_loss = (ltp - avg_price) * qty
            if row['action'] == 'Sell':
                profit_loss *= -1

            # Convert expiry_date to date
            exp = pd.to_datetime(row['expiry_date'], errors='coerce')
            exp = exp.date() if not pd.isna(exp) else None
            date_format = "%d %b %Y" #"%Y/%m/%d"
            contract = f"{row['stock_code'].lower()}-{exp.strftime(date_format)}-{int(sp)}-{row['right']}"
            strategy = getStrategy(contract)
            print(strategy)
            new_row = {
            'stock': row['stock_code'],
            'contract': contract,
            'act': row['action'],
            'qty': qty,
            'avg': avg_price,
            'ltp': ltp,
            'pl': round(profit_loss, 2),
            'strategy': strategy
            }
            new_rows.append(new_row)

        newdf = pd.DataFrame(new_rows)

        return newdf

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

def getContractLtp(cnt):
    #ltp=getContractLtp("nifty-02 Sep 2025-24000-Put")
    #{'Success': [{'exchange_code': 'NSE', 'product_type': '', 'stock_code': 'NIFTY', 'expiry_date': None, 'right': None, 'strike_price': 0.0, 'ltp': 24879.55, 'ltt': '22-Aug-2025 15:00:37', 'best_bid_price': 0.0, 'best_bid_quantity': '0', 'best_offer_price': 0.0, 'best_offer_quantity': '0', 'open': 25064.15, 'high': 25084.85, 'low': 24874.2, 'previous_close': 25083.75, 'ltp_percent_change': 0.814072855932626, 'upper_circuit': 0.0, 'lower_circuit': 0.0, 'total_quantity_traded': '0', 'spot_price': None}, {'exchange_code': 'NA', 'product_type': '', 'stock_code': 'NIFTY', 'expiry_date': None, 'right': None, 'strike_price': 0.0, 'ltp': 0.0, 'ltt': 'NA', 'best_bid_price': 0.0, 'best_bid_quantity': '0', 'best_offer_price': 0.0, 'best_offer_quantity': '0', 'open': 0.0, 'high': 0.0, 'low': 0.0, 'previous_close': 0.0, 'ltp_percent_change': 0.0, 'upper_circuit': 0.0, 'lower_circuit': 0.0, 'total_quantity_traded': '0', 'spot_price': None}], 'Status': 200, 'Error': None}
    dd=sb.getContractQuotes(cnt)
    ltp=dd['Success'][0]['ltp']
    return ltp

def UpdateTradeBook():
    #this procedure reads CSV file in download folder and update into the database all the trade value
    pass
if __name__=="__main__":
    ltp=getContractLtp("nifty-02 Sep 2025-24000-Put")
    print(ltp)
    #df=getopdf()
    #print(df.head())
    pass