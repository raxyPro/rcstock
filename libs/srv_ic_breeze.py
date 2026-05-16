# redirect URL
# 
#Rax-ram https://api.icicidirect.com/apiuser/login?api_key=y6W095C7%3d29181%24pJ480750n6%60b1334z
#Ray-rita https://api.icicidirect.com/apiuser/login?api_key=51%2B94N3MY669%40)!r)6we89a%5EK8064%3D90

from sys import path

import flask, pandas as pd,os, pickle,json , functools, uuid
from datetime import  datetime,timedelta
import numpy as np

CACHE_TO_DISK_ENABLED = True 
# cache to dis each call
def cache_to_disk(cache_filename):
    def decorator(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            if not CACHE_TO_DISK_ENABLED:
                return fn(*args, **kwargs)
            cache_dir="C:\\Users\\Hp\\ramsc-od\\OneDrive\\Data\\cache\\ic73\\"
            os.makedirs(cache_dir, exist_ok=True)
            # making the cache file name by adding all the arguments
            args_str = "_".join(map(str, args)) if args else ""
            kwargs_str = "_".join(f"{k}={v}" for k, v in kwargs.items()) if kwargs else ""
            extra = f"_{args_str}_{kwargs_str}" if args_str or kwargs_str else ""
            now = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
            unique_id = uuid.uuid4().hex
            cache_file = os.path.join(cache_dir, f"{cache_filename}_{now}{extra}_{unique_id}")

            result = fn( *args, **kwargs)
            #print(*args, **kwargs)
            try:
                #print("file written to disk")
                with open(cache_file, "w") as f:
                    json.dump(result, f)
            except Exception:
                print("file writing error")
            return result
        return wrapper
    return decorator

@cache_to_disk("contractQuotes.json")
def getContractQuotes(contract):
    #nifty-02Sep2025-24000-Put
    cnt=contract.split("-")
    sym=cnt[0].upper()
    exp=cnt[1]
    stk=cnt[2]
    r=cnt[3]
    exg = "NFO"
    if r == "Call" or r == "Put":        
        prd = "options"
    if r == "Fut" :
        prd = "futures"
        r = "others"

    try:
        exp_dt = datetime.strptime(exp, "%d%b%y")
    except ValueError:
        exp_dt = datetime.strptime(exp, "%d%b%Y")
    exp = exp_dt.strftime("%Y-%m-%d")
    
    exp=f"{exp}T00:00:00.000Z"
    print(sym,exg,prd,exp,stk,r)
    isec=getBreezeKey("icRax")
    try:
        pp = isec.get_quotes(stock_code=sym,exchange_code=exg,product_type=prd,right=r,strike_price=stk,expiry_date=exp)
    except Exception as e:
        print(f"Error in get_quotes: {e}")
        pp = {"Status": 0, "Error": f"Error in get_quotes: {e}", "Success": []}
    
    return pp

@cache_to_disk("option_chain.json")
def getOptionChain(ic,exp,otyp):
    isec = getBreezeKey("icRax")
    if ic=="BSESEN":
        exg="BSE" #does not work yet
    else:
        exg="NFO"
    #print(exg)
    try:
        pp = isec.get_option_chain_quotes(stock_code=ic, expiry_date=exp, right=otyp, exchange_code=exg, product_type='options')
    except Exception as e:
        print(f"Error in get_option_chain_quotes: {e}")
        pp = {"Status": 0, "Error": f"Error in get_option_chain_quotes: {e}", "Success": []}
    return pp

def getOptionChainDF(oc_dict):
    df=pd.DataFrame(oc_dict['Success'])
    df.columns=getShortColName(df.columns)
    col_type_map = {
        'stk': 'float',
        'spot_price': 'float'
    }
    for col, dtype in col_type_map.items():
        if col in df.columns:
            series = pd.to_numeric(df[col], errors='coerce')
            if dtype == 'int':
                df[col] = series.astype('Int64')
            else:
                df[col] = series.astype(dtype)    
    #df.drop(columns=['bbp',	'bbq',	'bop',	'boq','uc','lc','tqt'],inplace=True)
    return df

@cache_to_disk("trade_list.json")
def getTradeList(fdt,tdt,exg):
    isec = getBreezeKey("icRax")
    dd=isec.get_trade_list(from_date=f"{fdt}T06:00:00.000Z",
                        to_date=f"{tdt}T06:00:00.000Z",
                        exchange_code=exg,
                        product_type="",
                        action="",
                        stock_code="")
    return dd
def getTradeListDF(dd):
    df=pd.DataFrame(dd['Success'])
    df.columns=getShortColName(df.columns)
    #df.drop(columns=['dp_id','client_id','eatm_withheld_amount','settlement_code','cash_withheld_amount'],inplace=True)
    return df

def startProc(msg):
    print(f'{msg} started at {datetime.now()}')

def endProc(msg):
    print(f'{msg} ends at {datetime.now()}')

def init_breeze(ac,key1):
    from breeze_connect import BreezeConnect
    if ac=="icRax":
        isec = BreezeConnect(api_key="y6W095C7=29181$pJ480750n6`b1334z")
    if ac=="icRay":
        isec = BreezeConnect(api_key="51+94N3MY669@)!r)6we89a^K8064=90")
    try:
        if ac=="icRax":
            isec.generate_session(api_secret="820E21)x636e422~9261L30e0~0s1kMB",session_token=key1)
        if ac=="icRay":
            isec.generate_session(api_secret="90692553s53#13144lkIy63A36213`37",session_token=key1)

        return isec
    except Exception as e: 
        return(f'error {e}')
    finally:
        pass

def genSaveBreezeKey(ac,key1):
    #this procedure generate and save the object to file
    token_file = getStockPath()+ ac + 'breeze.token'
    with open(token_file, 'r') as file:
        saved_token=file.read()
        print(saved_token)
        if saved_token==key1:
            print("Token is same, no need to update")
            return
    from breeze_connect import BreezeConnect
    print(ac)
    if ac=="icRax":
        isec = BreezeConnect(api_key="y6W095C7=29181$pJ480750n6`b1334z")
    if ac=="icRay":
        isec = BreezeConnect(api_key="51+94N3MY669@)!r)6we89a^K8064=90")
    try:
        if ac=="icRax":
            isec.generate_session(api_secret="820E21)x636e422~9261L30e0~0s1kMB",session_token=key1)
        if ac=="icRay":
            isec.generate_session(api_secret="90692553s53#13144lkIy63A36213`37",session_token=key1)
        print(isec)
        print("Success")
    except Exception as e:
        print("error1")
        print(e)
    finally:
        pass

    #Save the session to Pickle
    import pickle    
    path=os.path.dirname(__file__)
    p2 = rf'{path}\config\breeze.key'
    with open(p2, 'wb') as file:
        # A new file will be created
        pickle.dump(isec, file)

    
    with open(token_file, 'w') as file:
        file.write(key1)

    #dfpf=ss.readpf()
def getBreezeKey(ac):
    import pickle
    path=os.path.dirname(__file__)
    p2 = rf'{path}/config\breeze.key'
    file=open(p2, 'rb')
    # Call load method to deserialze
    isec = pickle.load(file)
    return isec


def getStockPath():
    import os
    p = os.environ
    p1 = ""
    # print(p)
    if 'APPDEV' in p:
        p1 = os.environ['APPDEV'] + '\\'
    #print(p1)
    if len(p1) > 0:
        p2 = p1 + "\\pystock\\"
    return p2


def getCashQuotes(sym):
    isec=getBreezeKey("icRax")
    try:
        pp = isec.get_quotes(stock_code=sym,exchange_code="NSE",product_type="cash")
    except Exception as e:
        print(f"Error in get_quotes: {e}")
        pp = {"Status": 0, "Error": f"Error in get_quotes: {e}", "Success": []}
    return pp            

@cache_to_disk("getOrder.json")
def getAllOrders(from_date, to_date):
    isec = getBreezeKey("icRax")
    print(from_date, to_date)
    nse_orders = isec.get_order_list(exchange_code="NSE",from_date=f"{from_date}T00:00:00.000Z",to_date=f"{to_date}T23:59:59.000Z")
    print(nse_orders)
    # Fetch orders for NFO
    nfo_orders = isec.get_order_list(        exchange_code="NFO",from_date=f"{from_date}T00:00:00.000Z",to_date=f"{to_date}T23:59:59.000Z")
    print(nfo_orders)
    # Save both orders to file
    data_to_send = {"nse_orders": nse_orders, "nfo_orders": nfo_orders}
    return  data_to_send

@cache_to_disk("gethist.json")
def getHistQuotes(d_param):
    sym = d_param['sym']
    exg = d_param['exg']
    exp = d_param['exp']
    prd = d_param['prd']
    f_d = d_param['fdt']
    t_d = d_param['tdt']
    intv = d_param['intv']
    stk= d_param['stk']
    right= d_param['right']


    print(intv, f_d, t_d, sym, exg, prd, right, stk, exp)
    #exit(0)

    isec = getBreezeKey("icRax")
    data = isec.get_historical_data(interval=intv,
                                    from_date=f_d,
                                    to_date=t_d,
                                    stock_code=sym,
                                    exchange_code=exg,
                                    product_type=prd,
                                    right=right,
                                    strike_price=stk,
                                    expiry_date=exp)
    
    return data    
def getHistDataDF(dd):
    df=pd.DataFrame(dd["Success"])
    df.columns=getShortColName(df.columns)
    return df

def getTrend(isec, sym):
    import pandas as pd
    
    data=getHistData(isec,sym)

    df = pd.DataFrame(data["Success"])
    rcnt = df.shape[0]
    if rcnt == 0:
        long_term, med_term, short_term, super_trend = "No Data Stage 1"
        exit(0)
    df = df[['stock_code', 'datetime', 'open', 'high', 'low', 'close','volume']]
    # computing sma for 14day & 30day period
    df['sma20'] = df.close.rolling(20).mean()
    df['sma50'] = df.close.rolling(50).mean()
    df['sma100'] = df.close.rolling(100).mean()
    df['sma200'] = df.close.rolling(200).mean()
    df['sma10v'] = df.volume.rolling(10).mean()
    #print(df)
    # convert the 'datetime' column to Date format & other columns to number format
    df['datetime'] = pd.to_datetime(df['datetime'])
    for column in df.columns:
        if column == 'datetime':
            pass
        elif column == 'stock_code':
            pass
        else:
            df[column] = df[column].astype(float)
    df = df.dropna()

    # analyze the trend
    rcnt = df.shape[0]
    if rcnt > 0:
        # len(df)
        # display(df.iloc[rcnt-1])
        r = df.iloc[rcnt - 1]
        # print(f"Analysis for {r.stock_code}")
        long_term = 'Long Term is' + (' Bullish ' if r.close > r.sma200 else ' Bearish')
        med_term = 'Medium Term is' + (' Bullish ' if r.close > r.sma50 else ' Bearish')
        short_term = 'Short Term is' + (' Bullish ' if r.close > r.sma20 else ' Bearish')
        super_trend = 'Super Trend is' + (
            ' Bullish ' if r.close > r.sma20 and r.sma20 > r.sma50 and r.sma50 > r.sma200 else ' Range')
    else:
        long_term, med_term, short_term, super_trend = "No Data Stage 2"
    """
    print(long_term)
    print(med_term)
    print(short_term)
    print(super_trend)
    """

    return df, long_term, med_term, short_term, super_trend

def BuyOption(isec,s,e,r,st,q,ot,op,vd):
    if op=="":
        op="0.00"
    q=str(q)
    op=str(op)
    print(s, e, r, st, q, ot, op, vd)
    isec=getBreezeKey("icRax")
    d=isec.place_order(stock_code=s, exchange_code="NFO", product="options",
                       action="buy", order_type=ot, stoploss="0",quantity=q,
                       price=op,validity="day",validity_date=f"{vd}T06:00:00.000Z",
                       disclosed_quantity="0",expiry_date=f"{e}T06:00:00.000Z",
                       right=r,strike_price=st)
    return d


def SellOption(isec,s,e,r,st,q,ot,op,vd):
    if op=="":
        op="0.00"
    print(s, e, r, st, q, ot, op, vd)
    d=isec.place_order(stock_code=s, exchange_code="NFO", product="options",
                       action="sell", order_type=ot, stoploss="0",quantity=q,
                       price=op,validity="day",validity_date=f"{vd}T06:00:00.000Z",
                       disclosed_quantity="0",expiry_date=f"{e}T06:00:00.000Z",
                       right=r,strike_price=st)
    return d



def placeOrder(isec):
    isec.place_order(stock_code="ICIBAN",
                       exchange_code="NFO",
                       product="futures",
                       action="buy",
                       order_type="limit",
                       stoploss="0",
                       quantity="1375",
                       price="650",
                       validity="day",
                       validity_date="2022-03-19T06:00:00.000Z",
                       disclosed_quantity="0",
                       expiry_date="2022-06-30T06:00:00.000Z",
                       right="others",
                       strike_price="0",
                       user_remark="Test")
    isec.get_order_detail(exchange_code="NSE",
                            order_id="20220228N100000001")

#
def getFunds(isec):
    f = isec.get_funds()
    return f

def getDematHolding(isec):
    #{'Success': None, 'Status': 500, 'Error': 'No Data Found'}
    h = isec.get_demat_holdings()
    return h

    
@cache_to_disk("ic_pf_pos")
def getPFPos():
    isec = getBreezeKey("icRax")
    pp = isec.get_portfolio_positions()
    return pp

def getPFPosDF(dd):
    df = pd.DataFrame(dd['Success'])
    df.columns = getShortColName(df.columns)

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

@cache_to_disk("ic_trade_book")
def getTradeBook(fdt,tdt,exg):    
    isec = getBreezeKey("icRax")
    dd=isec.get_trade_list(from_date=f"{fdt}T06:00:00.000Z",
                        to_date=f"{tdt}T06:00:00.000Z",
                        exchange_code=f"{exg}",
                        product_type="",
                        action="",
                        stock_code="")

    return dd
def getTradeBookDF(dd):    
    df=pd.DataFrame(dd['Success'])
    df.columns=getShortColName(df.columns)
    df.drop(columns=['dp_id','client_id','ew_amt','stlcode','cw_amt'],inplace=True)
    return df

@cache_to_disk("ic_order_book")
def getOrderBook(exg, fdt, tdt):    
    isec = getBreezeKey("icRax")
    dd=isec.get_order_list(exchange_code=f"{exg}",from_date=f"{fdt}T00:00:00.000Z",
                        to_date=f"{tdt}T23:59:59.000Z"
                        )

    return dd
def getOrderBookDF(dd):    
    df=pd.DataFrame(dd['Success'])
    cols_to_keep = ['order_id', 'exchange_acknowledgement_date', 'parent_order_id', 'cover_quantity']
    df = df[cols_to_keep]
    df.columns=getShortColName(df.columns)
    return df



def mapCols(cols):
    col_map = {
        "segment": "seg",
        "product_type": "prd",
        "exchange_code": "exg",
        "stock_code": "sym",
        "expiry_date": "exp",
        "strike_price": "stk",
        "right": "opt",
        "action": "act",
        "quantity": "qty",
        "average_price": "avg",
        "settlement_id": "sid",
        "margin_amount": "mrgamt",
        "ltp": "ltp",
        "price": "prc",
        "stock_index_indicator": "si_ind",
        "cover_quantity": "Cover Quantity",
        "stoploss_trigger": "Stoploss Trigger",
        "stoploss": "Stoploss",
        "take_profit": "Take Profit",
        "available_margin": "Available Margin",
        "squareoff_mode": "Squareoff Mode",
        "mtf_sell_quantity": "MTF Sell Quantity",
        "mtf_net_amount_payable": "MTF Net Amount Payable",
        "mtf_expiry_date": "MTF Expiry Date",
        "order_id": "Order ID",
        "cover_order_flow": "Cover Order Flow",
        "cover_order_executed_quantity": "Cover Order Executed Qty",
        "pledge_status": "Pledge Status",
        "pnl": "P&L",
        "underlying": "Underlying",
        "order_segment_code": "Order Segment Code",
        "exchange_order_id": "oid_exg",
        "order_id": "oid",
    }
    return [col_map.get(col, col) for col in cols]   

def getShortColName(col):
    rcol=[]
    new_col_map = {'segment':'seg',
                   'product_type':'prd',
                   'exchange_code':'exg',
                   'stock_code':'ic_sym',
                   'expiry_date':'expdt',
                   'average_price':'avg',
                   'strike_price':'stk',
                   'open_interest':'oi',
                   'quantity':'qty',
                   'action':'act',
                   'best_bid_price':'bbp',
                   'best_offer_price':'bop',
                   'best_bid_quantity':'bbq',
                   'best_offer_quantity':'boq',
                   'ltp_percent_change':'lptc',
                   'upper_circuit':'uc',
                   'lower_circuit':'lc',
                   'total_quantity_traded':'tqt',
                   'total_buy_qty':'totbq',
                   'total_sell_qty':'totsq',
                   'previous_close':'pcls',
                   'average_cost':'avg',
                   'brokerage_amount':'brk',
                   'book_type':'bktype',
                   'settlement_code':'stlcode',
                   'eatm_withheld_amount':'ew_amt',
                   'cash_withheld_amount':'cw_amt'
                   }
    for c in col:
        if c in new_col_map:
           new = new_col_map[c]
           rcol.append(new)
        else:
           rcol.append(c)
    return rcol


def AddIndicator(df,param):
    num_cols = ['open', 'high', 'low', 'close', 'volume']
    df.loc[:, num_cols] = df.loc[:, num_cols].apply(pd.to_numeric, errors='coerce')
        
    #Convert to 4 hour
    
    
    
    # Ensure 'close' column is numeric for calculations
    df['open'] = pd.to_numeric(df['open'], errors='coerce')
    df['high'] = pd.to_numeric(df['high'], errors='coerce')
    df['low'] = pd.to_numeric(df['low'], errors='coerce')
    df['close'] = pd.to_numeric(df['close'], errors='coerce')
    df['volume'] = pd.to_numeric(df['volume'], errors='coerce')
    df['open'] = df['open'].round(2)
    df['high'] = df['high'].round(2)
    df['low'] = df['low'].round(2)
    df['close'] = df['close'].round(2)

    # Calculate Moving Averages
    if param.get('ma20'):
        df['ma20'] = df['close'].rolling(window=20).mean() # Changed to lowercase
    if param.get('ma50'):
        df['ma50'] = df['close'].rolling(window=50).mean() # Changed to lowercase
    if param.get('ma100'):
        df['ma100'] = df['close'].rolling(window=100).mean() # Calculate 100-period SMA
    if param.get('ma200'):
        df['ma200'] = df['close'].rolling(window=200).mean() # Calculate 200-period SMA

    if param.get('rsi'):
        import pandas_ta as ta
        df['rsi'] = df.ta.rsi(close=df['close'], length=14) # Changed to lowercase
    
    # Round numerical columns to 2 decimal places

    if param.get('ma20'):
        df['ma20'] = df['ma20'].round(2) # Changed to lowercase
    if param.get('ma50'):
        df['ma50'] = df['ma50'].round(2) # Changed to lowercase
    if param.get('ma100'):
        df['ma100'] = df['ma100'].round(2) # Round ma100
    if param.get('ma200'):
        df['ma200'] = df['ma200'].round(2) # Round ma200
    if param.get('rsi'):
        df['rsi'] = df['rsi'].round(2)   # Changed to lowercase
    
    return df


if __name__ == "__main__":
    contract="nifty-02 Sep 2025-24000-Put"
    dd=getContractQuotes(contract)
    print(dd)
