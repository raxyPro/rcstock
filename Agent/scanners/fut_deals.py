# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------
#this Program review the trade and option Position
#It reads the trade logs from database and open position from csv file and then analyze the trade and position and create a report for review
#
from datetime import datetime
import srv_ic_trade as st
import srv_config as ac
import os, pandas as pd


def main():
    global Path, base_dir, df, expdt, f, file_path, icici_data, k, next_3_months_expiry, nifty_expdt, sym, syms, t0
    t0 = datetime.now()
    base_dir=ac.temp_dir + "\\ic"

    icici_data={'OpenPos':0,'NiftyOC':0,'BankNiftyOC':1,'stockOC':1}
    #icici_data={'OpenPos':True,'NiftyOC':False,'BankNiftyOC':True}


    if icici_data['OpenPos']:

        print("Loading ICICI Data..........",datetime.now())    
        st.getOpenPosCSV()
        print(f"[{(datetime.now()-t0).total_seconds():.1f}s] Open Position Done")


    next_3_months_expiry=['26-May-2026','30-Jun-2026','28-Jul-2026']

    if icici_data['NiftyOC']:    
        print("Loading Option Chain for Nifty")
        sym="NIFTY" #CNXBAN NIFTY
    
        """
    expdt=['28-Apr-2026','05-May-2026','12-May-2026','19-May-2026']
    df=st.getFutLive(sym,expdt)    

    df=st.getOCLive(sym,expdt)    
    df.to_csv(f"{base_dir}\{sym}_nifty_weeks.csv", index=False)
    """

        nifty_expdt=next_3_months_expiry.copy()
        nifty_expdt.extend(['29-Sep-2026','29-Dec-2026'])

        from pathlib import Path

        file_path = Path(base_dir) / f"{sym}_all_months-option-chain.txt"

        df = st.getFutLive(sym, next_3_months_expiry)
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(df.to_string(index=False))

        df = st.getOCLive(sym, nifty_expdt)
        with open(file_path, "a", encoding="utf-8") as f:
            f.write("\n\n")
            f.write(df.to_string(index=False))
        


    if icici_data['BankNiftyOC']:
        print("Loading Option Chain for Bank Nifty")
        sym="CNXBAN"
    
        df=st.getOCLive(sym,next_3_months_expiry)    
        df.to_csv(f"{base_dir}\{sym}_next_3_months-option-chain.csv", index=False)
        print("Loading Option Chain for Bank Nifty")

    if icici_data['stockOC']:
        syms=["RAIVIK","RELIND","LIC","HDFBAN","HINAER","DIXTEC","ORAFIN","TCS","INFTEC","WIPRO","HCLTEC","INDHO"]
    
        for sym in syms:
            print(f"Loading Option Chain for {sym}")    
            expdt=next_3_months_expiry.copy()
        
            # if there is file exists after today 15:30 then ignore fetching oc from live and use existing file for analysis
            """
        oc_file=f"{base_dir}\{sym}_next_3_months-option-chain.csv"        
        if os.path.exists(oc_file):
            df_existing = pd.read_csv(oc_file)
            df = df_existing
        else:        
            df=st.getOCLive(sym,expdt)    
        """
            df=st.getOCLive(sym,expdt)    
            df.to_csv(f"{base_dir}\{sym}_next_3_months-option-chain.csv", index=False)
            print(f"Loading Option Chain for {sym} Completed....",datetime.now())

    for k in icici_data:
        if icici_data[k]:
            print("Loading ICICI Data Completed....",datetime.now())
            break






if __name__ == "__main__":
    main()
