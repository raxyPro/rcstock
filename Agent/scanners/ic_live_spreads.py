# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------
#agent_ic_ld.py = agent icicidirect live data
#get option chain live data and analyze for spread trade
from datetime import datetime
import srv_ic_trade as st
import srv_config as ac 
import os, pandas as pd


def main():
    global df, df_1, expdt, live_data, sym, t0, td
    td = ac.temp_dir + "\\ic"
    t0 = datetime.now()


    print("Loading Option Chain for Nifty")
    sym="NIFTY" #CNXBAN NIFTY

    live_data=False
    if live_data:
        expdt=['28-Apr-2026','05-May-2026','12-May-2026','19-May-2026']
        df=st.getOCLive(sym,expdt)    
        df.to_csv(f"{td}\{sym}_nifty_weeks.csv", index=False)    
    df = pd.read_csv(f"{td}\{sym}_nifty_weeks.csv")
    df['expdt'] = pd.to_datetime(df['expdt'], format='%d-%b-%Y')
    print(df.dtypes)

    print("Current Price for Nifty",df['spot_price'][0])

    df_1 = df[df['stk_price'] > df['spot_price']]
    print(df_1[['sym','expdt','stk_price','option_type','strike_price']].head(10))


if __name__ == "__main__":
    main()
