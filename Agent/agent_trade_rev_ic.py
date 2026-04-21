#this Program review the trade and option Position
#It reads the trade logs from database and open position from csv file and then analyze the trade and position and create a report for review
#
from datetime import datetime
import srv_trade as st
import os, pandas as pd

base_dir = r"C:\Users\Hp\ramsc-od\OneDrive\ADocs\Trading"
t0 = datetime.now()

icici_data={'OpenPos':0,'NiftyOC':1,'BankNiftyOC':1,'stockOC':1}
#icici_data={'OpenPos':True,'NiftyOC':False,'BankNiftyOC':True}

for k in icici_data:
    if icici_data[k]:
        print("Start icici breeze engine...")
        
        st.setBreezeKey("55367119") #21-Apr-26
        #https://www.rcpro.in/app/ic.php?apisession=55367119
        break

if icici_data['OpenPos']:

    print("Loading ICICI Data..........",datetime.now())    
    st.getOpenPosCSV(base_dir)
    print(f"[{(datetime.now()-t0).total_seconds():.1f}s] Open Position Done")

if icici_data['NiftyOC']:    
    print("Loading Option Chain for Nifty")
    sym="NIFTY" #CNXBAN NIFTY
    
    expdt=['13-Apr-2026','21-Apr-2026']
    df=st.getOCLive(sym,expdt)    
    df.to_csv(f"{base_dir}\{sym}_nifty_weeks.csv", index=False)

    expdt=['28-Apr-2026','26-May-2026','30-Jun-2026','29-Sep-2026','29-Dec-2026']
    df=st.getOCLive(sym,expdt)    
    df.to_csv(f"{base_dir}\{sym}_apr-to-dec-option-chain.csv", index=False)


if icici_data['BankNiftyOC']:
    print("Loading Option Chain for Bank Nifty")
    sym="CNXBAN"
    expdt=['30-Mar-2026','28-Apr-2026','26-May-2026','30-Jun-2026']
    df=st.getOCLive(sym,expdt)    
    df.to_csv(f"{base_dir}\{sym}_mar-to-jun-option-chain.csv", index=False)
    print("Loading Option Chain for Bank Nifty")

if icici_data['stockOC']:
    syms=["RAIVIK","RELIND","LIC","HDFBAN","HINAER","DIXTEC","ORAFIN","TCS","INFTEC","WIPRO","HCLTEC"]
    for sym in syms:
        print(f"Loading Option Chain for {sym}")    
        expdt=['28-Apr-2026','26-May-2026','30-Jun-2026']
        
        # if there is file exists after today 15:30 then ignore fetching oc from live and use existing file for analysis
        """
        oc_file=f"{base_dir}\{sym}_mar-to-jun-option-chain.csv"        
        if os.path.exists(oc_file):
            df_existing = pd.read_csv(oc_file)
            df = df_existing
        else:        
            df=st.getOCLive(sym,expdt)    
        """
        df=st.getOCLive(sym,expdt)    
        df.to_csv(f"{base_dir}\{sym}_mar-to-jun-option-chain.csv", index=False)
        print(f"Loading Option Chain for {sym} Completed....",datetime.now())

for k in icici_data:
    if icici_data[k]:
        print("Loading ICICI Data Completed....",datetime.now())
        break




