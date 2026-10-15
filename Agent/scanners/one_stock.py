# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------
#this Program review the trade and option Position
#It reads the trade logs from database and open position from csv file and then analyze the trade and position and create a report for review
#
from datetime import datetime
import srv_ic_breeze as ic
import srv_config as ac
import os, pandas as pd


def main():
    global c, current_dt, d, days_to_expiry, days_to_target, df_cash, df_fut, df_oc, dft, exp, expdt, fut, h, i, idx, l, load_cash_data, load_fut_data, load_oc_data, max_risk, next_3_months_expiry, nifty_target, o, pc, perc_gain_cpc, perc_gain_hl, perc_move_today, pnt_gain_cpc, pnt_gain_hl, pnt_move_today, pnt_mvoe_today, prem_disc, prem_disc_per_day, row, spt, sym, trades, vol
    load_cash_data=False
    load_fut_data=True
    load_oc_data=True

    sym="NIFTY" #CNXBAN NIFTY
    if load_cash_data :
        print("loading Cash Data ",datetime.now())
        #"Interval should be either '1minute', '5minute', '30minute', or '1day'"
        df_cash=ic.getCashLive(sym,"1day","23-05-2025","22-05-2026",from_cache=True)
        print(df_cash.tail(1))
        print("loading Cash Data Completed ",datetime.now())


    #loading Future Data
    next_3_months_expiry=['26-May-2026','30-Jun-2026','28-Jul-2026']

    if load_fut_data:
        print(f"Loading Future  for {sym} Data for Nifty")
        df_fut = ic.getFutLive(sym, next_3_months_expiry,from_cache=True)
        print(df_fut.head(5))
    if load_oc_data:
        print(f"Loading Option Chain for Nifty {sym} ")
        next_3_months_expiry.extend(['29-Sep-2026','29-Dec-2026'])
        df_oc = ic.getOCLive(sym, next_3_months_expiry,from_cache=True)
        print(df_oc.head(1))

    #starting cash analysis
    if load_cash_data :

        df_cash['p_close']=df_cash['close'].shift(1)
        o,h,l,c,pc,vol=df_cash.iloc[-1][['open','high','low','close','p_close','volume']]

        print(f"Cash Analysis for {sym} on {df_cash.iloc[-1]['dt'].strftime('%d-%b-%Y')} ")
        pnt_move_today=round(c-o,2)
        perc_move_today= round((c-o)/pc*100,2)
        pnt_gain_cpc=round(c-pc,2)
        perc_gain_cpc= round((c-pc)/pc*100,2)
        pnt_gain_hl=round(h-l,2)
        perc_gain_hl=round((h-l)/pc*100,2)
        print(f"Nifty Cash Last Close: {pc}, Current Close: {c}")
        print(f"Today's Move in Points ={pnt_move_today}, Perc Change: {perc_move_today}%")
        print(f"Previous Close to Close Point Gain ={pnt_gain_cpc}, Perc Change: {perc_gain_cpc}%")
        print(f"High to Low Point Gain = {pnt_gain_hl} , High-Low Range: {perc_gain_hl}% ")   

    print("Future Analysis for Nifty")
    if load_fut_data:

    # Let's assume current_dt is the trading date for the row or today's date
    # If 'current_dt' is already a column in your DataFrame, replace 'current_dt' with row['date']
        current_dt = pd.to_datetime("2026-05-24")  
        for idx, row in df_fut.iterrows():
            o, h, l, c, spt = row[['open', 'high', 'low', 'close', 'spot']]
            expdt = row['expiry'].strftime('%d-%b-%Y')        
            # --- TASK: Add Days to Expiry & Premium/Discount per Day ---
            # Calculate total days remaining to expiry
            days_to_expiry = (row['expiry'] - current_dt).days        
            # Calculate premium/discount
            prem_disc = round(c - spt, 2)        
            # Calculate premium/discount per day (handle division by zero if it expires today)
            if days_to_expiry > 0:
                prem_disc_per_day = round(prem_disc / days_to_expiry, 2)
            else:
                prem_disc_per_day = prem_disc  # Today is expiry day
            # -----------------------------------------------------------
        
            # Rest of your calculations
            pnt_mvoe_today = round(c - o, 2)
            perc_move_today = round((c - o) / o * 100, 2)
        
            print(
                f"Expiry: {expdt} | Days Left: {days_to_expiry} | Spot: {spt} | Close: {c} | "
                f"Prem/Disc: {prem_disc} | Prem Per Day: {prem_disc_per_day} | Today Move: {pnt_mvoe_today}"
            )

    if load_oc_data:
        nifty_target = 24500 
        days_to_target =  30

        exp="29-Dec-2026"

        dft = df_oc.query("expdt==@exp and stk>=spot_price and ltp_put>0")
        dft.sort_values(by='stk',ascending=False,inplace=True)
        print(dft.head(5))
        trades = []
        fut  = df_fut.iloc[2]
        for i , row in dft.iterrows():
            d= {}
            #long future
        
            d['Strategy'] ='buy future, buy put'
        
            d['spot'] = row['spot_price']
            d['future expiry'] = fut.expiry
            d['fut cmp'] = fut.close

            d['option expiry'] = row['expdt']
            d['put strike'] = row['stk']
            d['put price'] = row['ltp_put']
            max_risk=fut.close-row['spot_price']
            max_risk  =  max_risk + (row['spot_price']-row['stk']) + row['ltp_put']
            d['max risk'] = max_risk
            trades.append(d)
        dft=pd.DataFrame(trades)
        print(dft)


if __name__ == "__main__":
    main()
