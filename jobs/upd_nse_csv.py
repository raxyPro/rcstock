import pandas as pd
import pystock_conf as PYC

def upd_nse_fo(f,c1):
    def upd_fo(sym):
        sql = f"update tblstockmaster set {c1}='Y' where nseCode='{sym}'"
        if PYC.exeSQL(sql) == False:
            print("Error Resetting FO Stock")
        else:
            print("FO Stock Flag Successfull" , sym)

    print("Updating FO from NseIndia")
    sql="update tblstockmaster set {c1}=''"
    if PYC.exeSQL(sql) == False:
        print("Error Resetting FO Stock")
    else:
        print("FO Stock Reset Successfull")

    df = pd.read_csv(f)
    df.rename(columns=lambda x: x.lower(), inplace=True)
    df.rename(columns=lambda x: x.strip(), inplace=True)
    df.rename(columns=lambda x: x.replace('\n', ''), inplace=True)
    #df=df.set_index("symbol")
    df['symbol'].apply(upd_fo)

    #print(df)





fdir = r'C:\Users\Rampal\Downloads'
tdir = r'C:\Users\Rampal\Downloads\Processed'

#f = r'C:\Users\Rampal\Downloads\MW-SECURITIES-IN-F&O-23-Mar-2021.csv'
#upd_nse_fo(f,'fostock')

f = r'C:\Users\Rampal\Downloads\MW-NIFTY-50-23-Mar-2021.csv'
upd_nse_fo(f,'nse50')
