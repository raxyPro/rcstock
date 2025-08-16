# redirect URL
# 
#Rax-ram https://api.icicidirect.com/apiuser/login?api_key=y6W095C7%3d29181%24pJ480750n6%60b1334z
#Ray-rita https://api.icicidirect.com/apiuser/login?api_key=51%2B94N3MY669%40)!r)6we89a%5EK8064%3D90

import flask
import pandas as pd
import os
import pickle
from datetime import  datetime,timedelta
import json 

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
    p2=getStockPath()
    p2 =p2+ac+'breeze.key'
    with open(p2, 'wb') as file:
        # A new file will be created
        pickle.dump(isec, file)

    #dfpf=ss.readpf()
def getBreezeKey(ac):
    import pickle
    p2=getStockPath()
    p2 =p2+ac+'breeze.key'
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


def getFOQuotes(mode,p_d):

    sym=p_d['stock_code']
    exg = p_d['exchange_code']
    prd = p_d['product_type']
    exp = p_d['expiry_date']
    stk = p_d['strike_price']
    r = p_d['right']
    file_name=f"cash_quotes_nse_{sym}_{exg}_{prd}_{stk}_{r}_{exp}.json"
    file_path = getFileDir()+file_name

    
    try:
        
        if mode == "Disk":
           success, data = read_isec_from_disk(file_name)
           if success:
              return success, data
           else:
              print("Error reading from disk, fetching data from API instead.")
           # Assuming isec.get_portfolio_positions() returns a dict with 'Success' key
           #print("getCashQuotes entry",datetime.now())   
        
        isec=getBreezeKey("icRax")
        #print("getCashQuotes exit",datetime.now())
        pp = isec.get_quotes(stock_code=sym,exchange_code=f"{exg}",product_type=f"{prd}",right=f"{r}",strike_price=f"{stk}",expiry_date=exp)
        #print("getCashQuotes main",datetime.now())
        if "Success" in pp:
            with open(file_path, "w") as f:
                json.dump(pp, f, indent=2)
        return True, pp
    except Exception as e:
        print(f"Error in getCashQuotes: {e}")
        return False, {"Fail":f"Error in getFOQuotes: {e}"}


def getCashQuotes(mode,sym):

    file_name=f"cash_quotes_nse_{sym}.json"
    file_path = getFileDir()+file_name
    try:
        if mode == "Disk":
            success, data = read_isec_from_disk(file_name)
            if success:
                return success, data
            else:
                print("Error reading from disk, fetching data from API instead.")
        # Assuming isec.get_portfolio_positions() returns a dict with 'Success' key
        #print("getCashQuotes entry",datetime.now())   
        isec=getBreezeKey("icRax")
        #print("getCashQuotes exit",datetime.now())
        pp = isec.get_quotes(stock_code=sym,exchange_code="NSE",product_type="cash")
        #print("getCashQuotes main",datetime.now())
        if "Success" in pp:
            with open(file_path, "w") as f:
                json.dump(pp, f, indent=2)
        return True, pp
    except Exception as e:
        print(f"Error in getCashQuotes: {e}")
        return False, {"Fail":f"Error in getCashQuotes: {e}"}
            

def getAllOrders(mode, from_date, to_date):
    isec = getBreezeKey("icRax")
    file_name = f"orders_{from_date}_{to_date}.json"
    file_path = getFileDir() + file_name

    # If mode is Disk, try reading the saved file
    if mode == "Disk":
        success, data = read_isec_from_disk(file_name)
        if success:
            # Extract orders from the loaded file and combine them
            nse_orders = data.get("nse_orders", {})
            nfo_orders = data.get("nfo_orders", {})
            nse_df = pd.DataFrame(nse_orders['Success']) if nse_orders.get('Success') else pd.DataFrame()
            nfo_df = pd.DataFrame(nfo_orders['Success']) if nfo_orders.get('Success') else pd.DataFrame()
            combined_df = pd.concat([nse_df, nfo_df], ignore_index=True)
            return True, combined_df
        else:
            print("Error reading from disk, fetching data from API instead.")

    # Fetch orders for NSE
    nse_orders = isec.get_order_list(
        exchange_code="NSE",
        from_date=f"{from_date}T00:00:00.000Z",
        to_date=f"{to_date}T23:59:59.000Z"
    )
    nse_df = pd.DataFrame(nse_orders['Success']) if nse_orders.get('Success') else pd.DataFrame()
    print("NSE orders head:")
    print(nse_df.head())

    # Fetch orders for NFO
    nfo_orders = isec.get_order_list(
        exchange_code="NFO",
        from_date=f"{from_date}T00:00:00.000Z",
        to_date=f"{to_date}T23:59:59.000Z"
    )
    nfo_df = pd.DataFrame(nfo_orders['Success']) if nfo_orders.get('Success') else pd.DataFrame()
    print("NFO orders head:")
    print(nfo_df.head())

    # Save both orders to file
    data_to_save = {"nse_orders": nse_orders, "nfo_orders": nfo_orders}
    with open(file_path, "w") as f:
        json.dump(data_to_save, f, indent=2)

    # Read back the saved orders from file
    with open(file_path, "r") as f:
        saved_orders = json.load(f)

    # Create DataFrames from the saved data
    nse_saved = saved_orders.get("nse_orders", {})
    nfo_saved = saved_orders.get("nfo_orders", {})
    nse_df = pd.DataFrame(nse_saved['Success']) if nse_saved.get('Success') else pd.DataFrame()
    nfo_df = pd.DataFrame(nfo_saved['Success']) if nfo_saved.get('Success') else pd.DataFrame()

    # Combine DataFrames
    combined_df = pd.concat([nse_df, nfo_df], ignore_index=True)
    return True, combined_df

def getHistQuotes(mode, d_param):
    sym = d_param['stock_code']
    exg = d_param['exchange_code']
    exp = d_param['expiry_date']
    prd = d_param['product_type']
    f_d = d_param['from_date']
    t_d = d_param['to_date']
    int = d_param['interval']
    stk= d_param['strike_price']
    right= d_param['right']

    file_name = f"hist_data_{sym}_{exg}_{exp}_{prd}_{f_d}_{t_d}_{int}_{stk}_{right}.json"
    file_path = getFileDir() + file_name

    print(int, f_d, t_d, sym, exg, prd, right, stk, exp)
    #exit(0)

    try:
        if mode == "Disk":
            success, data = read_isec_from_disk(file_name)
            if success:
                return success, data
            else:
                print("Error reading from disk, fetching data from API instead.")

        isec = getBreezeKey("icRax")
        data = isec.get_historical_data(interval=int,
                                        from_date=f_d,
                                        to_date=t_d,
                                        stock_code=sym,
                                        exchange_code=exg,
                                        product_type=prd,
                                        right=right,
                                        strike_price=stk,
                                        expiry_date=exp)
        
        
        if "Success" in data:
            with open(file_path, "w") as f:
                json.dump(data, f, indent=2)
        return True, data
    except Exception as e:
        print(f"Error in getHistData: {e}")
        return False, {"Fail": f"Error in getHistData: {e}"}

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




def getFileDir():
    file_dir="C:\\Users\\Hp\\Dropbox\\AppDev\\data\\"
    return file_dir

def read_isec_from_disk(file_name="portfolio_positions.json"):
    """
    Reads portfolio data from a JSON file and returns a success flag and DataFrame.
    """
    
    file_path = getFileDir()+file_name
    print(file_name)
    if os.path.exists(file_path):
        try:
            #print("read_isec_from_disk entry",datetime.now())   
            with open(file_path, "r") as f:
                pp = json.load(f)
            #print("read_isec_from_disk exit",datetime.now())   
            return True, pp
        except Exception as e:
            print(f"Error reading from disk: {e}")
            return False, pd.DataFrame()
    else:
        print("Disk Data file not found.")
        return False, pd.DataFrame()

def getPFPos(mode):
    file_name="portfolio_positions.json"
    file_path = getFileDir()+"portfolio_positions.json"
    
    try:
        
        if mode == "Disk":
            return read_isec_from_disk(file_name)
        else:
            # Assuming isec.get_portfolio_positions() returns a dict with 'Success' key
            print("getBreezeKey entry",datetime.now())   
            isec=getBreezeKey("icRax")
            print("getBreezeKey exit",datetime.now())
            pp = isec.get_portfolio_positions()
            print("getBreezeKey main",datetime.now())
            if "Success" in pp:
                with open(file_path, "w") as f:
                    json.dump(pp, f, indent=2)
            return True, pp

    except Exception as e:
        print(f"Error in getPFPos: {e}")
        return False, {"Fail":f"Error in getPFPos: {e}"}

def getOptionChain(mode,ic,exp,otyp):
    file_name=f"option_chain_call_{ic}_{exp}_{otyp}.json"
    file_path = getFileDir()+file_name
    print(ic,exp,otyp)
    try:
        
        if mode == "Disk":
            success, data = read_isec_from_disk(file_name)
            if success:
                return success, data
            else:
                print("Error reading from disk, fetching data from API instead.")
        
        # Assuming isec.get_portfolio_positions() returns a dict with 'Success' key
        print("getOptionChain entry", datetime.now())   
        isec = getBreezeKey("icRax")
        print("getOptionChain exit", datetime.now())
        pp = isec.get_option_chain_quotes(stock_code=ic, expiry_date=exp, right=otyp, exchange_code='NFO', product_type='options')            
        print("getOptionChain main", datetime.now())
        if "Success" in pp:
            with open(file_path, "w") as f:
                json.dump(pp, f, indent=2)
        return True, pp

    except Exception as e:
        print(f"Error in getOptionChain: {e}")
        return False, {"Fail":f"Error in getOptionChain: {e}"}    
    
if __name__ == "__main__":
    from_date = "2025-08-13"
    to_date = "2025-08-14"


    res,df=getAllOrders("Disk",from_date, to_date)
    print(df)
