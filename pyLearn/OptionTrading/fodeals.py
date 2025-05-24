#Link for data download

#https://www1.nseindia.com/products/content/derivatives/equities/archieve_fo.htm
#https://www1.nseindia.com/products/content/equities/equities/archieve_eq.htm

import os
import pandas as pd
import numpy as np
from itertools import permutations
from pathlib import Path

def LoadData():

    downloads_path = str(Path.home() / "Downloads")
    #downloads_path

    #Setting up FO Data Frame
    fo_file = downloads_path+"\\fo21JUL2022bhav.csv"
    fo = pd.read_csv(fo_file)
    fo.rename(columns=lambda x: x.lower(),inplace=True)
    fo.rename(columns=lambda x: x.strip(),inplace=True)
    fo.rename(columns={'option_typ':'typ'},inplace=True)
    fo.rename(columns={'instrument':'inst'},inplace=True)
    fo.drop(fo.loc[fo['expiry_dt']!='28-Jul-2022'].index,inplace=True)
    fo.drop(fo.loc[fo['open_int']==0].index,inplace=True)
    fo.drop(fo.loc[fo['contracts']==0].index,inplace=True)

    print("fo file loaded ",len(fo))

    #Setting up cash Data Frame
    cm_file = downloads_path+"\\cm21JUL2022bhav.csv"
    cm = pd.read_csv(cm_file)
    cm.rename(columns=lambda x: x.lower(),inplace=True)
    cm.rename(columns=lambda x: x.strip(),inplace=True)
    cm=cm[cm['series']=='EQ']
    cm.set_index('symbol',inplace=True)

    print("cm file loaded ",len(cm))

    #print(cm.columns)

    #Setting up Lot Data Frame
    lot_file = downloads_path+"\\fo_mktlots.csv"
    lot = pd.read_csv(lot_file)
    #Trip and lower the columns
    lot.rename(columns=lambda x: x.lower(),inplace=True)
    lot.rename(columns=lambda x: x.strip(),inplace=True)



    #find where symbol is "Derivatives on Individual Securities" and remove the row
    ind=lot.loc[lot['underlying'] == "Derivatives on Individual Securities"].index
    lot=lot.drop(ind)
    lot.head(10)

    #rename  first month column
    col_name=lot.columns[2]
    lot.rename(columns = {col_name:'lot'}, inplace = True)
    #drop the remaining column , 3rd column onwards 3: list all teh list value from 3 rd till end
    lot.drop(lot.columns[3:], inplace=True, axis=1)
    lot['symbol'] =lot['symbol'].apply(lambda x: x.strip())


    print("lot file loaded ",len(lot))



    #print("basic setup done")

    #Update Lot
    def UpdateLot(s):
        try:
            #l = lot.loc[s].lot
            #print(s)
            dfl=lot.query(f"symbol=='{s}'")
            l=dfl.iloc[0,2]
        except Exception as e:
            l=0
        return l

    fo['lot'] = fo['symbol'].apply(UpdateLot)
    fo['lot']=fo['lot'].astype(int)
    #fo[fo['lot']>0].shape
    print("symbol and lot uploaded")
    #fo

    #Update Cash
    def UpdateCash(s):
        try:
            l = cm.loc[s].close
        except Exception as e:
            l=0
        return l

    fo['cash'] = fo['symbol'].apply(UpdateCash)
    fo['cash']=fo['cash'].astype(int)
    #fo[fo['lot']>0].shape
    print("cash update done")
    #fo
    fo['prem'] = fo['close'] * fo['lot']
    fo['pl'] = fo['close'] - fo['open']
    fo['oi'] = fo['open_int'] / fo['lot']
    syms=['symbol','expiry_dt','strike_pr','typ','open','high','low','close','oi','lot','prem','pl']
    fo1=fo[syms]


    file_path = downloads_path+'\\fo_calc.csv'
    if os.path.isfile(file_path):
       os.remove(file_path)
       print("File has been deleted")
    else:
      print("File does not exist")

    fo.to_csv(file_path)
    print ("file exported")
    fo1 = fo1.query('symbol == "ITC" & expiry_dt == "28-Jul-2022" & open>0 & close>0 & typ != "XX"').copy()
    #fo1.sort_values(by=['pl'], inplace=True)
    fo1.sort_values(by=['typ','oi'], inplace=True)
    return fo1

if __name__=="__main__":
    fo1=LoadData()
    fo1.head()