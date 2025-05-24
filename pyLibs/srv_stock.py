def readpf():
    import pandas as pd
    import os
    p1=os.environ['HOMEPATH']
    p2=p1+r"\Dropbox\InvestingTrading\StockTrackingPython.xlsx"
    df = pd.read_excel(p2)
    df.rename(columns=lambda x: x.strip() if isinstance(x, str) else x, inplace=True)
    return df
def getstocks(grp):
    l=[]
    if grp=='NIFTYINFRA':
        p='https://www.niftyindices.com/indices/equity/thematic-indices/nifty-infrastructure'
        l=['DLF']
        import pandas as pd
        df=pd.read_csv(r'C:\raxData\nseFiles\ind_niftyinfralist.csv')
        return df['Symbol'].to_list()
    return l

def getOptionChain(ncode):
    pass

    # id INT AUTO_INCREMENT PRIMARY KEY,
    # ncode VARCHAR(10) NOT NULL,
    # edt DATE NOT NULL,
    # bdt DATETIME NOT NULL,
    # stk decimal(10,2) NOT Null,
    # opn decimal(10,2),
    # hgh decimal(10,2),
    # low decimal(10,2),
    # cls decimal(10,2),
    # oi decimal(12,2), 
    # chg_oi decimal(12,2), 
    # lot bigint,
    # prem decimal(10,2),
    # dis decimal(10,2),
    # -- Adjust the precision and scale as needed
    # UNIQUE KEY idx_oc_d1t (ncode, edt,bhavdt)


if __name__=="__main__":
    df=readpf()
    print(df)


