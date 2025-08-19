def getEquityID(sym):
    df=pd.read_csv(r"C:\raxData\dhanhq\api-scrip-master.csv",low_memory=False)
    secID=df.query(f"SEM_EXM_EXCH_ID =='NSE' and SEM_TRADING_SYMBOL=='{sym}' and SEM_INSTRUMENT_NAME=='EQUITY'")['SEM_SMST_SECURITY_ID'].iloc[0]        
    return secID