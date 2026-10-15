# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------
#backtest a simple strategy based on 100 ma and rsi
#buy when price is below 100 ma - 100 point, close position when price is crosses back 100 sma
#Sell when price is above 100 ma + 100 point, close position when price is crosses back 100 sma

#
import srv_ic_breeze as ic
import srv_ic_trade as st
import srv_config as ac
import pandas as pd
import srv_mysql as aq


def main():
    global cols_2_show, conn, dd, df, live_data, param
    pd.set_option("display.max_rows", None)
    pd.set_option("display.max_columns", None)
    pd.set_option("display.width", None)
    pd.set_option("display.max_colwidth", None)

    conn=aq.get_mysql_conn()
    #st.setBreezeKey("54931525") #07-Mar-26 - set one time ie enough

    param={'sym': 'NIFTY', 
           'exg': 'NFO', 'exp': '2024-03-28', 
           'prd': 'options', 'fdt': '2024-03-01T00:00:00.000Z', 
           'tdt': '2024-03-27T23:59:59.000Z', 'intv': "1minute", 
           'stk': 19500, 'right': 'call'}
    live_data=True
    if live_data:
        dd=ic.getHistQuotes(param)
        #print(dd)
        df=pd.DataFrame(dd['Success'])
        df.columns=ic.getShortColName(df.columns)
        cols_2_show="ic_sym,datetime,open,high,low,close,volume,ma100"
        cols_2_show=list(cols_2_show.split(","))
        #print(df[cols_2_show].head(10))
        df=ic.AddIndicator(df,{'ma100':True,'rsi':False})
        df[cols_2_show].to_csv(ac.temp_dir + "histm100data.csv", index=False)
    else:
        df=pd.read_csv(ac.temp_dir + "histm100data.csv")

    print(df.tail(10))


if __name__ == "__main__":
    main()
