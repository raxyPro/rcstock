import pandas as pd, numpy as np

from ic import ic_key
from ic.positions import map_pos_col
from datetime import datetime

def placeAutoTradeOrder(isec,current_trade):


    print("Placing order for ", current_trade)
    act=current_trade['action']
    prd=current_trade['product_type']
    cont=current_trade['contract']
    print(cont)
    ic_sym=cont.split("|")[0]
    exp_dt=cont.split("|")[1]    
    stk=cont.split("|")[2]
    right=cont.split("|")[3]
    qty=current_trade['quantity']
    otyp="limit" #only limit is allowed for now, market order is not allowed by IC, need to check if this can be changed in the website settings
    pp=getContQuotes(isec,cont)
    if act == "Buy":
        price=pp['Success'][0]['best_offer_price']
    if act == "Sell":
        price=pp['Success'][0]['best_bid_price']
    

    val_dt=pd.to_datetime(exp_dt).strftime("%Y-%m-%d")
    dd=isec.place_order(stock_code=ic_sym,
                       exchange_code="NFO",
                       product=prd,
                       action=act,
                       order_type=otyp,
                       stoploss="0",
                       quantity=qty,
                       price=price,
                       validity="day",
                       validity_date=f"{val_dt}T06:00:00.000Z",
                       disclosed_quantity="0",
                       expiry_date=f"{exp_dt}T06:00:00.000Z",
                       right=right,
                       strike_price=stk,
                       user_remark="auto")
    
    #isec.get_order_detail(exchange_code="NSE",  order_id="20220228N100000001")
    return dd

def getContQuotes(isec,cont):
    #nifty-02Sep2025-24000-Put
    cnt=cont.split("|")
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

    
    exp=f"{exp}T00:00:00.000Z"
    #print(sym,exg,prd,exp,stk,r)
    isec=ic_key.getBreezeKey("icRax")
    try:
        pp = isec.get_quotes(stock_code=sym,exchange_code=exg,product_type=prd,right=r,strike_price=stk,expiry_date=exp)
    except Exception as e:
        print(f"Error in get_quotes: {e}")
        pp = {"Status": 0, "Error": f"Error in get_quotes: {e}", "Success": []}
    
    return pp
