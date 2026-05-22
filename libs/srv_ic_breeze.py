# redirect URL
# 
#Rax-ram https://api.icicidirect.com/apiuser/login?api_key=y6W095C7%3d29181%24pJ480750n6%60b1334z
#Ray-rita https://api.icicidirect.com/apiuser/login?api_key=51%2B94N3MY669%40)!r)6we89a%5EK8064%3D90

from sys import path
import flask, pandas as pd, os, pickle, json, functools, uuid
from datetime import datetime, timedelta
import numpy as np

from ic import orders, positions
from ic import ic_key

ic_key.genSaveBreezeKey("icRax","55713786")
isec=ic_key.getBreezeKey("icRax")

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

@cache_to_disk("ic_pf_pos")
def getPFPos():
    isec = ic_key.getBreezeKey("icRax")
    pp = isec.get_portfolio_positions()
    return pp

def getPFPosDF(dd):
    import ic.positions 
    return positions.getPFPosDF(dd)

@cache_to_disk("ic_order_book")
def getOrderBook(exg, fdt, tdt):    
    isec = ic_key.getBreezeKey("icRax")
    dd=isec.get_order_list(exchange_code=f"{exg}",from_date=f"{fdt}T00:00:00.000Z",
                        to_date=f"{tdt}T23:59:59.000Z"
                        )

    return dd
def getOrderBookDF(dd):    
    import ic.orders
    return orders.getOrderBookDF(dd)


def placeAutoTradeOrder(current_trade):    
    import ic.ic_trade
    return ic.ic_trade.placeAutoTradeOrder(current_trade)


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
    isec=ic_key.getBreezeKey("icRax")
    try:
        pp = isec.get_quotes(stock_code=sym,exchange_code=exg,product_type=prd,right=r,strike_price=stk,expiry_date=exp)
    except Exception as e:
        print(f"Error in get_quotes: {e}")
        pp = {"Status": 0, "Error": f"Error in get_quotes: {e}", "Success": []}
    
    return pp

@cache_to_disk("option_chain.json")
def getOptionChain(ic,exp,otyp):
    isec = ic_key.getBreezeKey("icRax")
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
    isec = ic_key.getBreezeKey("icRax")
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




def getCashQuotes(sym):
    
    try:
        pp = isec.get_quotes(stock_code=sym,exchange_code="NSE",product_type="cash")
    except Exception as e:
        print(f"Error in get_quotes: {e}")
        pp = {"Status": 0, "Error": f"Error in get_quotes: {e}", "Success": []}
    return pp            

@cache_to_disk("getOrder.json")
def getAllOrders(from_date, to_date):
    import ic.orders
    return ic.orders.getAllOrders(from_date, to_date)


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

    
@cache_to_disk("ic_trade_book")
def getTradeBook(fdt,tdt,exg):    
    isec = ic_key.getBreezeKey("icRax")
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

if __name__ == "__main__":
    contract="nifty-02 Sep 2025-24000-Put"
    dd=getContractQuotes(contract)
    print(dd)
