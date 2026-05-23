import os
import time
from datetime import datetime
import pandas as pd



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

def getFutLive(isec, sym, expdt, from_cache):
    expiries = expdt if isinstance(expdt, list) else [expdt]
    expiries = [datetime.strptime(e, "%d-%b-%Y").strftime("%d%b%y") for e in expiries]
    
    fut_lines=[]
    fut_dict = {}
    for exp in expiries:
        cont = f"{sym}-{exp}-0-Fut"
        print(f"Fetching futures data for {cont} (from_cache={from_cache})...")
        pp = None
        if from_cache :
            pp=quoteExists(cont)
            #print(f"Cache {'hit' if pp else 'miss'} for {cont} {pp is not None}" )
        if pp is None:
            pp = isec.get_quotes(stock_code=sym,exchange_code="NFO",product_type="futures",right="others",strike_price=0,expiry_date=exp)        
            
        opn = pp['Success'][0]['open']        
        hgh = pp['Success'][0]['high']
        low = pp['Success'][0]['low']
        cls = pp['Success'][0]['ltp']
        spt = pp['Success'][0]['spot_price']
        fut_dict = {
            'symbol': sym,
            'expiry': exp,
            'open': opn,    
            'high': hgh,
            'low': low,
            'close': cls,
            'spot': spt}
        saveCont(cont, pp)            
        fut_lines.append(fut_dict)
        time.sleep(.5)        

    df = pd.DataFrame(fut_lines)
    return df

def getOptionChainLive(isec, sym, expdt, otyp):
    if sym=="BSESEN":
        exg="BSE" #does not work yet
    else:
        exg="NFO"
    #print(exg)
    try:
        pp = isec.get_option_chain_quotes(stock_code=sym, expiry_date=expdt, right=otyp, exchange_code=exg, product_type='options')
    except Exception as e:
        print(f"Error in get_option_chain_quotes: {e}")
        pp = {"Status": 0, "Error": f"Error in get_option_chain_quotes: {e}", "Success": []}
    return pp

def getOptionChainCache(isec, sym, expdt, otyp):
    cont=f"{sym}-{expdt}-{otyp}-option-chain"

    pp =  quoteExists(cont)
    if pp is None:
        pp = getOptionChainLive(isec, sym, expdt, otyp)
        saveCont(cont, pp)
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

def getOCLive(isec,sym, expdt,from_cache):


    expiries = expdt if isinstance(expdt, list) else [expdt]


    call_list = []
    put_list = []

    for exp in expiries:
        
        if from_cache:
            cdd = getOptionChainCache(isec, f"{sym}", exp, "Call")
            pdd = getOptionChainCache(isec, f"{sym}", exp, "Put")
        else:
            cdd = getOptionChainLive(isec, f"{sym}", exp, "Call")
            pdd = getOptionChainLive(isec, f"{sym}", exp, "Put")

        dfc = getOptionChainDF(cdd)
        
        #exit(1)
        dfp = getOptionChainDF(pdd)

        call_list.append(dfc)
        put_list.append(dfp)

    # combine all expiries
    dfcall = pd.concat(call_list, ignore_index=True)
    dfput  = pd.concat(put_list, ignore_index=True)


    #cols = ['ic_sym', 'expdt', 'stk', 'ltp', 'ltt', 'spot_price']

    dfc = dfcall.copy()
    dfp = dfput.copy()

    # remove spot_price from put side so it stays single after merge
    dfp = dfp.drop(columns=['spot_price'])

    # merge all calls and puts for all expiries
    oc = (
        dfc.merge(
            dfp,
            on=['ic_sym', 'expdt', 'stk'],
            how='outer',
            suffixes=('_call', '_put')
        )
    ).copy()

    # sort properly
    oc = oc.sort_values(['ic_sym', 'expdt', 'stk']).reset_index(drop=True)

    out = []

    for (sym, expdt), g in oc.groupby(['ic_sym', 'expdt'], dropna=False):
        g = g.sort_values('stk').copy()

        # infer strike step for this expiry
        step = g['stk'].diff().dropna().abs().median()

        # fallback if median cannot be found
        if pd.isna(step) or step == 0:
            step = 50

        # take +/- 10 strikes around spot for this expiry
        spot = g['spot_price'].dropna().iloc[0] if g['spot_price'].notna().any() else None

        if spot is not None:
            lower = spot - 10 * step
            upper = spot + 10 * step
            g = g[(g['stk'] >= lower) & (g['stk'] <= upper)].copy()

            # mark nearest strike as anchor
            g['dist_from_spot'] = (g['stk'] - spot).abs()
            g['remark'] = ''
            idx = g['dist_from_spot'].idxmin()
            g.loc[idx, 'remark'] = 'anchor'
        else:
            g['dist_from_spot'] = pd.NA
            g['remark'] = ''

        out.append(g)

    # final option chain for all expiries in one dataframe
    oc_all = pd.concat(out, ignore_index=True)
    #aprint(oc_all.columns)
    

    col1 = [
        'ic_sym', 'expdt', 'ltt_call', 'ltp_call',
        'stk', 'ltp_put', 'ltt_put', 'oi_call', 'chnge_oi_call', 'totbq_call', 'totsq_call',
        'oi_put', 'chnge_oi_put', 'totbq_put', 'totsq_put','spot_price', 'remark'
    ]

    oc_all = oc_all[col1].sort_values(['ic_sym', 'expdt', 'stk']).reset_index(drop=True)
    return oc_all


def saveCont(cont, data):
    import srv_config as ac
    op_file_path = ac.temp_dir + rf'ic\{cont}_quote.json'
    with open(op_file_path, "w", encoding="utf-8") as f:
        f.write(str(data))

def quoteExists(cont):
    import srv_config as ac
    op_file_path = ac.temp_dir + rf'ic\{cont}_quote.json'
    if file_latest(op_file_path):
        with open(op_file_path, "r", encoding="utf-8") as f:
            data = f.read()
            return eval(data)
        
    else:
        return None


def file_latest(op_file_path):
    now = datetime.now()

    market_open  = now.replace(hour=9,  minute=15, second=0, microsecond=0)
    market_close = now.replace(hour=15, minute=30, second=0, microsecond=0)
    after_4pm    = now.replace(hour=16, minute=0, second=0, microsecond=0)
    file_exists= os.path.exists(op_file_path)
    if not file_exists:
        return False
    # FIXED: Added missing closing parenthesis at the end
    file_time = datetime.fromtimestamp(os.path.getmtime(op_file_path))

    # Condition: file must be from today AND saved after 4 PM
    # FIXED: Changed _now.date() to now.date()
    file_valid = (
        file_exists and
        file_time.date() == now.date() and
        file_time > after_4pm
    )
    return file_valid