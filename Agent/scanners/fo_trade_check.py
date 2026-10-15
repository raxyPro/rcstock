# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------
#use this scrip to analze and backtest a trade


import time
import math
import os
import pandas as pd
import srv_mysql as aq
import srv_config as ac


temp_dir = ac.temp_dir
conn=aq.get_mysql_conn()
print(temp_dir,conn)

def get_ltp(sym,strike,typ,exp):
    query = "select cls from tblfo where sym=%s and stk=%s and opt=%s and expdt=%s order by dt desc limit 1"
    cursor = conn.cursor()
    cursor.execute(query, (sym, strike, typ, exp))
    result = cursor.fetchone()
    if result:
        return result[0]
    else:
        return None


def main():
    global act, close, exp, leg1, leg2, ltp, pf, price, qty, strike, sym, trade, trades, typ
    leg1="Sell|Nifty|03.Feb.26|26100|CE|650|50.29|30.79"
    leg2="Sell-Nifty-03.Feb.26-24500-PE-650-48.92-79.48"
    trades=[leg1,leg2]

    for trade in trades:
        act=trade.split("-")[0]
        sym=trade.split("-")[1]
        exp=trade.split("-")[2]
        strike=trade.split("-")[3]
        typ=trade.split("-")[4]
        qty=trade.split("-")[5]
        price=trade.split("-")[6]
        if len(leg1.split("-"))>7:
            close=trade.split("-")[7]
            pf=round(float(close)-float(price),2)*int(qty)
        else:
            ltp=get_ltp(sym,strike,typ,exp)
            close=0
        ltp=get_ltp(sym,strike,typ,exp)
        print(ltp)
        print(act,sym,exp,strike,typ,qty,price,close)

        #print(trade)
        #df = pd.read_sql("select * from tblyahoo where sym=%s", conn, params=(trade,))
        #print(df.head())


if __name__ == "__main__":
    main()
