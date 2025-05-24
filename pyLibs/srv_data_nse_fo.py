#pip install --upgrade jupyterhub
#pip install --upgrade --user nbconvert
#FO-https://www1.nseindia.com/products/content/derivatives/equities/archieve_fo.htm 13-03-2023
#https://www.nseindia.com/all-reports-derivatives

import pandas as pd
#pd.set_option('display.max_rows',None)
import numpy as np

#Setting up FO Data Frame
from pathlib import Path
#file_path = str(Path.home() / "Downloads")
file_path=fo_file=cm_file=lot_file=lot_file_new=lot_file1=""

def timesnow():
    print(fo_file)
    from datetime import datetime
    #format_data = "%d/%m/%y %H:%M:%S.%f"
    #dt=datetime.strptime(str(datetime.now()),format_data)
    return datetime.now()

def fo_load_init():
    global file_path,fo_file,cm_file,lot_file,lot_file_new,lot_file1
    file_path = "c:\\raxData\\nseFiles"

    from datetime import datetime,timedelta 
    #t=datetime.today() - timedelta.days(1)
    t=datetime(2024,5,24)
    t=t.strftime("%d%b%Y").upper()
    

    fo_file = file_path+f"\\fo\\fo{t}bhav.csv"
    cm_file = file_path+f"\\cm\\cm{t}bhav.csv"
    lot_file = file_path+"\\fo_mktlots.csv"
    lot_file_new=file_path+"\\nse_fo_contracts.csv"
    lot_file1 = file_path+"\\lot.csv"

    print("Init Done")

def fo_load_step1():
    # --- Step 1 - Load data into dataFrames
    #print(fo_file)
    fo = pd.read_csv(fo_file)
    fo.rename(columns=lambda x: x.lower(), inplace=True)
    fo.rename(columns=lambda x: x.strip(), inplace=True)
    fo.rename(columns={'option_typ': 'typ'}, inplace=True)
    fo.drop('unnamed: 15', axis=1, inplace=True)

    # Setting up cash Data Frame
    cm = pd.read_csv(cm_file)
    cm.rename(columns=lambda x: x.lower(), inplace=True)
    cm.rename(columns=lambda x: x.strip(), inplace=True)
    cm = cm[cm['series'] == 'EQ']
    cm.set_index('symbol', inplace=True)

    # old method of lot file - i keep the code as it is but not use
    lot = pd.read_csv(lot_file)
    lot.rename(columns=lambda x: x.lower(), inplace=True)  # How2-lower the columsn in data frame
    lot.rename(columns=lambda x: x.strip(),
               inplace=True)  # How2 - remove leading and trailing Space from the column Name
    lot.rename(columns={'underlying': 'name'}, inplace=True)
    c = lot.columns[2]
    lot.rename(columns={f'{c}': 'lot'}, inplace=True)
    lot.drop(lot[lot['name'].str.startswith("Derivatives")].index, inplace=True)
    lot['symbol'] = lot['symbol'].str.strip()
    lot.set_index('symbol', inplace=True)  # Set Index to existing variable
    lot.to_csv(lot_file1)
    #new method of using code
    df=pd.read_csv(lot_file_new)
    #df.head(10)
    dk=df.groupby('TckrSymb').min()
    dk.index.name='symbol'
    dk.reset_index(inplace=True)
    dk.index.name='sno'
    dk.rename(columns={'MinLot':'lot'},inplace=True)
    dk[['symbol','lot']].to_csv(lot_file1)

    # lot.drop('symbol',inplace=True)# remove the row where the index is 'Symbol' - in FO Nse there is extra line of row heading
    # lot.reset_index(inplace=True)
    print("basic setup done")
    return fo,cm,lot

def fo_load_step2(fo,cm,lot):
    # --- Step 2 - prepare the fo dataset

    import time
    begin = time.time()

    fo1 = fo.query('open_int!=0 and open!=0 and high!=0 and low!=0').copy()
    cm1 = cm.copy()
    lot1 = lot['lot'].copy()
    #cm1.loc['NIFTY', 'close'] = 22,957.10
    #cm1.loc['BANKNIFTY', 'close'] = 48,971.65
    #cm1.loc['FINNIFTY', 'close'] = 0

    cm1.rename(columns={'close': 'cash'}, inplace=True)
    cm1 = cm1['cash'].copy()

    fo1 = fo1.merge(cm1, on='symbol', how='left')
    fo1 = fo1.merge(lot1, on='symbol', how='left')

    convert_dict = {'cash': float, 'lot': float}
    fo1 = fo1.astype(convert_dict)

    fo1['prem'] = fo1['open'] * fo1['lot']
    fo1['pl'] = fo1['close'] - fo1['open']
    fo1['plamt'] = fo1['pl'] * fo1['lot']
    fo1['oi'] = fo1['open_int'] / fo1['lot']
    fo1['c_oi'] = fo1['chg_in_oi'] / fo1['lot']

    cols = ['symbol', 'expiry_dt', 'strike_pr', 'typ', 'open', 'high', 'low', 'close', 'cash', 'oi', 'c_oi', 'lot',
            'prem', 'pl','plamt']
    fo1 = fo1[cols].copy()
    fo1.to_csv(file_path + "\\fo_calc.csv")
    print("fo1 is exported fo_calc.csv ")

    end = time.time()
    print(f"Total runtime of the program is {end - begin}")
    return fo1

def get_syms():
    import sqlite3
    conn = sqlite3.connect('c:\\raxdata\\raxStock.db')
    print("Opened database successfully")
    df_ic = pd.read_sql_query("SELECT * from nse_ic_code where nse50='Yes'", conn)
    df_ic.tail(5)
    df_ic.drop(df_ic.loc[df_ic['ic_key'].isin(['ODICEM', 'METHEA'])].index, inplace=True, axis=0)
    syms = df_ic['symbol'].to_list()
    print("Symbol loaded in variable 'syms'")
    return syms