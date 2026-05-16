import srv_ic_breeze as ic
import pandas as pd
import importlib
import json
import pystock_conf as pc
import os
from datetime import datetime
import srv_config as ac
importlib.reload(ic)

# Symbol-type registry — "I" = Index, "S" = Stock
# Add new symbols here as needed
SYM_TYPE = {
    "NIFTY"  : "I",
    "CNXBAN" : "I",
    "NIFFIN" : "I",
    "BSESEN" : "I",
}

#general functions
def setBreezeKey(key):
    if key is None:
        path=os.path.dirname(__file__)
        fl=open(rf"{path}/config/libs.config","r")
        jskey=json.load(fl)
        ky=jskey['rax_breeze_id']['key']
        dt=jskey['rax_breeze_id']['date']
        if ky=="" or dt=="":
            print("Breeze Key is missing. Please update the key in confing\\libs.config with today's date.")
            return False
        key=ky if dt==datetime.now().strftime("%d-%b-%Y") else None 
    if key is None:
        print("Breeze Key is missing or expired. Please update the key in confing\\libs.config with today's date.")
        return False
    ic.genSaveBreezeKey("icRax",key)
setBreezeKey(None) # set the key from config file or environment variable

def getBreezeObject():
    #get the onject to interact with breeze API
    return ic.getBreezeKey("icRax")

def getBreezeIC():
    
    return ic #return breeze lib

def get_exp_dates():
    # This function retrieves the available expiry dates from the database or any other source
    exp_dates = ["27-01-2026", "03-02-2027", "10-02-2027"]  # Example static data
    df = pd.DataFrame(exp_dates, columns=["expiry_date"])
    return df

def getTradeBooks(fdt,tdt,exg):
    dd=ic.getTradeList(fdt,tdt,exg)
    df=ic.getTradeBookdf(dd)
    return df

def getFutLive(sym, expdt):
    import time
    expiries = expdt if isinstance(expdt, list) else [expdt]
    expiries = [datetime.strptime(e, "%d-%b-%Y").strftime("%d%b%y") for e in expiries]
    fut_lines=[]
    fut_dict = {}
    for exp in expiries:
        cont = f"{sym}-{exp}-0-Fut"
        #print(cont)
        pp=ic.getContractQuotes(cont)
        time.sleep(.1)
        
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
            
        fut_lines.append(fut_dict)
        
    df = pd.DataFrame(fut_lines)
    return df

def getOCLive(sym, expdt):


    expiries = expdt if isinstance(expdt, list) else [expdt]


    call_list = []
    put_list = []

    for exp in expiries:
        
        cdd = ic.getOptionChain(f"{sym}", exp, "Call")
        pdd = ic.getOptionChain(f"{sym}", exp, "Put")

        dfc = ic.getOptionChainDF(cdd)
        
        #exit(1)
        dfp = ic.getOptionChainDF(pdd)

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

def placeICOrder(act, sym, exp, right, strike, qty, remark, exch, typ,prc):
    isec=ic.getBreezeKey("icRax")
    from datetime import datetime, timedelta, timezone
    def alnum20(s):
        return "".join(ch for ch in str(s) if ch.isalnum())[:20] or "trade"

    def iso_z(dt):
        return dt.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")

    print(f"PLACE: {act.upper()} {qty} {sym} {right} {strike} exp={exp} exch={exch} remark={remark}")
    resp = isec.place_order(
        stock_code=sym,
        exchange_code=exch,
        product="options",
        action=act,
        order_type=f"{typ}",
        stoploss="0",
        quantity=str(qty),
        price=f"{prc}",
        validity="day",
        validity_date=iso_z(datetime.now(timezone.utc)),
        disclosed_quantity="0",
        expiry_date=datetime.strptime(exp, "%d-%b-%Y").replace(tzinfo=timezone.utc).isoformat(),
        right=right,
        strike_price=str(strike),
        user_remark=remark,
    )
    return resp

def get_option_chain(ic,expdt):
    import srv_optchn as srv_oc
    oc = srv_oc.get_option_chain_instance()
    oc.fetchOptionChain(ic, expdt )
    #print(oc.call_dict,oc.put_dict)
    
    print("Call Dict Structure:", json.dumps(oc.call_dict, indent=2, default=str)[:500])
    print("Put Dict Structure:", json.dumps(oc.put_dict, indent=2, default=str)[:500])

    #print
    #html=oc.getOChtml()
    
    generic = oc.build_generic_option_chain(oc.call_dict, oc.put_dict, ic, expdt, source="breeze")
    print("Generic Option Chain Structure:", json.dumps(generic, indent=2, default=str)[:500])
    return generic

def getHistQuotes(sym, from_date, to_date):
    dd=ic.getHistQuotes(sym, from_date, to_date)
    df=ic.getHistQuotesDF(dd)
    return df

#orders -----------------------------------------------
def getOrdersNFO(fdt, tdt):
    dd=ic.getOrders("nfo", fdt, tdt)
    df=ic.getOrdersDF(dd)
    return df
def getOrders(exg, fdt, tdt):
    from_date = fdt.strftime("%Y-%m-%d")    
    to_date = tdt.strftime("%Y-%m-%d")


    data=ic.getAllOrders(from_date, to_date)
    #print(data)
    if not data:
        return pd.DataFrame()

    df1 = pd.DataFrame(data['nse_orders']['Success'])
    df2 = pd.DataFrame(data['nfo_orders']['Success'])
    df = pd.concat([df1, df2], ignore_index=True)
    df.drop(columns=['parent_order_id', 'modification_number',
        'exchange_acknowledgement_date', 'SLTP_price','exchange_order_id',
        'exchange_acknowledge_number', 'initial_limit', 'intial_sltp', 'LTP',
        'limit_offset', 'mbc_flag', 'cutoff_price', 'validity_date','disclosed_quantity','cancelled_quantity','user_remark'], inplace=True)
    #print(df.columns)
    cols=['oid',  'exg', 'ic', 'prd', 'act', 'typ', 'sl', 'qty','prc','valid','exp','right','stk','aprc','pqty','status','odt']
    df.columns=cols
    return df


def format_orders(df):
    if df.empty:    
        return df
    #print(df.columns)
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

def UpdateOrderDB(df):

    for _, row in df.iterrows():
        exp_date = pd.to_datetime(row['exp'], errors='coerce')
        expdt = exp_date.strftime('%d%b%y') if pd.notnull(exp_date) else ''
        stk = ("{:.2f}".format(row['stk'])).rstrip('0').rstrip('.') if isinstance(row['stk'], (int, float)) else row['stk']
        odt = pd.to_datetime(row['odt'], errors='coerce').strftime('%Y-%m-%d %H:%M:%S')
        cont=f"{row['ic']}-{expdt}-{stk}-{row['right']}"
        print(cont,odt)
        ac="IC"
        sql=f"""
        INSERT INTO stockdata.tblorder(ac,odt,oid, ic, cont, act, qty, avgp, sts) 
        VALUES('{ac}', '{odt}', '{row['oid']}', '{row['ic']}', '{cont}', '{row['act']}', {row['qty']}, {row['aprc']}, '{row['status']}')
        """
        print(sql)
        try:
            pc.exeSQL(sql)
            pass
        except Exception as e:
            print(f"Error executing SQL: {e}")
    return True

def getOrdersDB():
    sql = "SELECT * FROM stockdata.tblorder order by oid desc"
    res, df = pc.getDF(sql)
    return df

#open Positions -----------------------------------------------
def getOpenPos():
    dd=ic.getPFPos()
    dfp=ic.getPFPos_df(dd)
    dfp['expdt'] = dfp['expdt'].fillna('01-01-1900')
    dfp['right'] = dfp['right'].fillna('cash')
    dfp['stk'] = dfp['stk'].fillna(0)
    
    # build standardised cont key so all callers can use it directly
    dfp = dfp.drop(columns=["cont"], errors="ignore")
    dfp["right"] = dfp["right"].astype(str).str[0].str.upper()
    dfp["_sym_sfx"] = dfp["ic_sym"].astype(str).str.upper().map(
        lambda s: SYM_TYPE.get(s, "S")   # default to Stock if not in registry
    )

    def _build_cont(row):
        prd = str(row.get("prd", "")).strip().lower()
        sym = str(row["ic_sym"])
        exp = str(row["expdt"])
        sfx = row["_sym_sfx"]
        if prd == "futures":
            return f"FUT-{sym}-{exp}-{sfx}"
        # options
        rgt = row["right"]
        stk = int(row["stk"])
        return f"OPT-{sym}-{exp}-{stk}-{rgt}-E-{sfx}"

    dfp["cont"] = dfp.apply(_build_cont, axis=1)
    dfp = dfp.drop(columns=["_sym_sfx"])
    return dfp

def getOpenPosCSV():

    t0 = datetime.now()

    print(f"[{(datetime.now()-t0).total_seconds():.1f}s] Open Position Fetching...")

    _now = datetime.now()

    _market_open  = _now.replace(hour=9,  minute=15, second=0, microsecond=0)
    _market_close = _now.replace(hour=15, minute=30, second=0, microsecond=0)
    _after_4pm    = _now.replace(hour=16, minute=0, second=0, microsecond=0)

    _op_file_tmp = ac.temp_dir + r'\ic\ic_open_pos.csv'

    _file_exists = os.path.exists(_op_file_tmp)

    _file_time = (
        datetime.fromtimestamp(os.path.getmtime(_op_file_tmp))
        if _file_exists else None
    )

    # Condition: file must be from today AND saved after 4 PM
    _file_valid = (
        _file_exists and
        _file_time.date() == _now.date() and
        _file_time > _after_4pm
    )

    if _file_valid:
        print(f"[{(datetime.now()-t0).total_seconds():.1f}s] "
              f"Using cached open_pos.csv (saved at {_file_time:%H:%M:%S})")

    elif _now < _market_open:
        print(f"[{(datetime.now()-t0).total_seconds():.1f}s] "
              f"Before market open — {'using cached file' if _file_exists else 'fetching'}")

        if not _file_exists:
            df = getOpenPos()
            df.to_csv(_op_file_tmp, index=False)

    else:
        df = getOpenPos()
        df.to_csv(_op_file_tmp, index=False)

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
            d_to_e = (exp - pd.Timestamp.now()).days
            exp = exp.date() if not pd.isna(exp) else None
            date_format = "%d%b%y" #"%Y/%m/%d"
            contract = f"{row['stock_code'].lower().strip()}-{exp.strftime(date_format).strip()}-{int(sp)}-{row['right'].strip()}"
            strategy = "" 
            cash_price=getCashQuotes(row['stock_code'])
            print(strategy)
            new_row = {
            'stock': row['stock_code'],
            'contract': contract,
            'd2e': f"{d_to_e} Days",
            'cash': cash_price,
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

def _normalize_contract(cnt):
    # Supports: nifty-27Jan2026-24000-Put, nifty-27Jan26-24000-Put, nifty|27-01-2026|24000|Put
    if "|" in cnt:
        parts = cnt.split("|")
        if len(parts) != 4:
            return cnt
        sym, exp, stk, r = parts
        exp = exp.strip()
        try:
            expdt = pd.to_datetime(exp, format="%d-%m-%Y")
        except Exception:
            try:
                expdt = pd.to_datetime(exp)
            except Exception:
                return cnt
        exp_fmt = expdt.strftime("%d%b%y")
        return f"{sym.strip()}-{exp_fmt}-{stk.strip()}-{r.strip()}"
    return cnt

def getContractLtp(cnt):
    #ltp=getContractLtp("nifty-02 Sep 2025-24000-Put")
    #{'Success': [{'exchange_code': 'NSE', 'product_type': '', 'stock_code': 'NIFTY', 'expiry_date': None, 'right': None, 'strike_price': 0.0, 'ltp': 24879.55, 'ltt': '22-Aug-2025 15:00:37', 'best_bid_price': 0.0, 'best_bid_quantity': '0', 'best_offer_price': 0.0, 'best_offer_quantity': '0', 'open': 25064.15, 'high': 25084.85, 'low': 24874.2, 'previous_close': 25083.75, 'ltp_percent_change': 0.814072855932626, 'upper_circuit': 0.0, 'lower_circuit': 0.0, 'total_quantity_traded': '0', 'spot_price': None}, {'exchange_code': 'NA', 'product_type': '', 'stock_code': 'NIFTY', 'expiry_date': None, 'right': None, 'strike_price': 0.0, 'ltp': 0.0, 'ltt': 'NA', 'best_bid_price': 0.0, 'best_bid_quantity': '0', 'best_offer_price': 0.0, 'best_offer_quantity': '0', 'open': 0.0, 'high': 0.0, 'low': 0.0, 'previous_close': 0.0, 'ltp_percent_change': 0.0, 'upper_circuit': 0.0, 'lower_circuit': 0.0, 'total_quantity_traded': '0', 'spot_price': None}], 'Status': 200, 'Error': None}
    cnt = _normalize_contract(cnt)
    dd=sb.getContractQuotes(cnt)
    ltp=dd['Success'][0]['ltp']
    return ltp

def getCashQuotes(sym):
    pp = sb.getCashQuotes(sym)
    ltp=pp['Success'][0]['ltp']
    return ltp

def UpdateTradeBook():
    #this procedure reads CSV file in download folder and update into the database all the trade value
    pass

#strategies
def getStrategyOrders():
    sql=f"select * from tblstrg order by sdt desc"
    res,df = pc.getDF(sql)
    return df

def buildOpenPosition(df):
    # This function will build the open position DataFrame
    # login of Open Position

    df.loc[df['act'] == 'Sell', 'qty'] *= -1
    df.groupby()

    new_rows = []
    df.groupby('cont')
    for _, row in df.iterrows():
            new_row = {
            'stock': row['ic'],
            'contract': row['cont'],
            }
            new_rows.append(new_row)

    return pd.DataFrame(new_rows)

def make_strg_table(df):
    html=""    
    for _, row in df.iterrows():
        html += "<div>"
        html += f"<strong>Strategy Key:</strong> {row['skey']} | <strong>Type:</strong> {row['styp']} | <strong>Instrument:</strong> {row['inst']} | <strong>Status:</strong> {row['sts']} | <strong>P&L:</strong> {row['pl']} | <strong>Start Date:</strong> {row['sdt']} | <strong>End Date:</strong> {row['edt']} | <strong>Result:</strong> {row['res']}"
        html += "<table border=1>"
        sql=f"select 	odt,	oid,	ic,	cont,	act,	qty,	avgp,	sts from tblorder where skey='{row['skey']}'"
        res,df1 = pc.getDF(sql)
        df1=buildOpenPosition(df1)
        html += "<table><tr>"
        for col in df1.columns:
            html += f"<td>{col}</td>"
        html += "</tr>"
        for _,row in df1.iterrows():
            html += "<tr>"
            for col in df1.columns:
                html += f"<td class='w3-padding'>{row[col]}</td>"
            html += "</tr>"
        html += "</table></div>"

    return html

def checkStrgExists(skey):
    sql=f"select count(*) as tot from tblstrg where skey='{skey}'"
    res,data = pc.getData(sql)
    print(data)
    if data[0]['tot']>0:
        return True
    else:
        return False

def createNewsStrg(strg_json):
    import pystock_conf as pc
    #newst={"inst":"Nifty","styp":"longStraddle","skey":"sep-1","sts":"Open","res":"","pl":0.00,"sdt":"24-Aug-2025","edt":""}
    sql=f"insert into tblstrg (inst,styp,skey,sts,pl,sdt) values('{strg_json['inst']}','{strg_json['styp']}','{strg_json['skey']}','{strg_json['sts']}','{strg_json['pl']}','{strg_json['sdt']}')"
    #print(sql)
    ret = pc.exeSQL(sql)
    return ret

def setOrderKey(order_id, strategy_key):
    if checkStrgExists(strategy_key)==False:
        print("Strategy Does not exists.")
        return False

    sql = f"UPDATE tblorder SET skey='{strategy_key}' WHERE oid='{order_id}'"
    ret = pc.exeSQL(sql)
    print(ret)
    return ret



if __name__=="__main__":
    #print(getOrders())
    #ltp=getContractLtp("nifty-27Jan2026-25000-Put")
    #print(ltp)
    oc=get_option_chain("NIFTY","27-01-2026")
    #print(oc)

    #df=getopdf()
    #print(df.head())
    pass
