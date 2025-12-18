#initialize the database
#check for config files

nse_cm="""
CREATE TABLE nsecm(
    dt TEXT,
    sym TEXT,
    series TEXT,
    opn REAL,
    hgh REAL,
    low REAL,
    cls REAL,
    lst REAL,
    pclose REAL,
    tqty INTEGER,
    tval REAL,
    ts TEXT,
    trd INTEGER
)"""

nse_fo="""
CREATE TABLE "nsefo" (
	"dt"	DATE,
	"sym"	TEXT,
	"expdt"	DATE,
	"typ"	TEXT,
	"stk"	REAL,
	"opn"	REAL,
	"hgh"	REAL,
	"low"	REAL,
	"cls"	REAL,
	"lst"	REAL,
	"pclose"	REAL,
	"cash"	REAL,
	"tqty"	INTEGER,
	"tval"	REAL,
	"ts"	TEXT,
	"trd"	INTEGER,
	"stp"	REAL,
	"oi"	REAL,
	"chg_oi"	REAL,
	"txn"	INTEGER,
	"lot"	INTEGER
)
"""


exp_dates = {
    'Aug2025': {'fromDate':'2025-08-01','toDate':'2025-08-31' },
    'Sep2025': {'fromDate':'2025-09-01','toDate':'2025-09-30' },
    'Oct2025': {'fromDate':'2025-10-01','toDate':'2025-10-28' },
    'Nov2025': {'fromDate':'2025-11-01','toDate':'2025-11-25' },
    'Dec2025': {'fromDate':'2025-12-01','toDate':'2025-12-30' },
    'Jan2026': {'fromDate':'2026-01-01','toDate':'2026-01-27' },
    'Feb2026': {'fromDate':'2026-02-01','toDate':'2026-02-24' },
    'Mar2026': {'fromDate':'2026-03-01','toDate':'2026-03-31' }
    } 

#['2025-09-25', '2025-10-30', '2025-11-27', '2025-12-25']

import os
print(os.environ['APPDEV'])

import sys
import agent_config as ac

import json, socket,os,sys,sqlite3 , pandas as pd
from datetime import datetime


local_db_dir=ac.data_dir + "\\bhav\\" + ac.pc + "\\"
nse_conn=sqlite3.connect(local_db_dir+'nse_cash.db')
nse_cur=nse_conn.cursor()
nse_cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='nsecm'")
if not nse_cur.fetchone():
    nse_cur.execute(nse_cm)
    nse_conn.commit()

print("NSE DB connected")

local_db_dir=ac.data_dir + "\\bhav\\" + ac.pc + "\\"

fo_conn=sqlite3.connect(local_db_dir+'nse_fo.db')
fo_cur=fo_conn.cursor()
fo_cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='nsefo'")
if not fo_cur.fetchone():
    fo_cur.execute(nse_fo)
    fo_conn.commit()

print("FO DB connected")


filepath=ac.data_dir + "\\nseFiles\\2025"
print(filepath)
#exit(1)

os.chdir(filepath)
print(os.getcwd())
fl=os.listdir(filepath)
#print(fl)
file_count = 0
for i in fl:    
    fltype=""
    if i.endswith('.zip'):
        if i.startswith('BhavCopy_NSE_FO'):
            fltype="fo"
            #print("this is FO file ", i)
        elif i.startswith('BhavCopy_NSE_CM'):
            fltype="cm"
            #print("this is CM file ", i)
        elif i.startswith('fo') and i.endswith('bhav.csv.zip'):
            fltype="fo-old"
            print("this is old fo file ", i)
        else:
            fltype="other"
            print("this is other file ", i)
            if os.path.exists("other")==False:
                os.mkdir("other")
            os.replace(i, "other\\"+i)
    if fltype in ['fo', 'cm']:
       file_count = file_count + 1 
       # Insert file metadata into the database
       nse_cur.execute("select * from filesmaster where fname=?",(i,))
       if not nse_cur.fetchone():
           nse_cur.execute("INSERT INTO filesmaster (fname, ftype, fsize, ts, norec, uload) VALUES (?, ?, ?, ?, ?, ?)",
                       (i, fltype, os.path.getsize(i), datetime.now(), 0, ''))
           nse_conn.commit()
           print(f"Inserted metadata for file: {i}")


fdate = datetime.strptime("05-Sep-2025", "%d-%b-%Y")
tdate = datetime.strptime("01-Oct-2025", "%d-%b-%Y")
#print(fdate,tdate)

#fdate="05-Sep-2025"

def getDate(fname):
    parts = fname.split('_')
    if len(parts) > 6:
        dt = parts[6]  # '20240715'
        dt = datetime.strptime(dt, '%Y%m%d').date()
        #print("Extracted date from filename:", dt)
        return dt
    else:
        return ''
    
nse_cur.execute("SELECT * FROM filesmaster WHERE uload=''")
f = nse_cur.fetchall()
column_names = [description[0] for description in nse_cur.description]
df = pd.DataFrame(f, columns=column_names)
# print("Column names:", column_names)
print(df)

for index, row in df.iterrows():
    #print(row['fname'], row['ftype'])
    dt=getDate(row['fname'])
    fl=row['fname']
    if os.path.exists(fl)==False:
        print(f"File {fl} does not exist, skipping.")
        continue
    ftype=row['ftype']
    print("Processing file:", fl, "of type:", ftype)
    print(dt)
    # Update the database with the number of records and upload timestamp
    df1 = pd.read_csv(row['fname'], compression='zip')
    norec = df1.shape[0]
    print(dt, f" Number of records in {row['ftype']} file:", norec)
    #print(df1.head())

    if ftype == 'fo':
        print("enter in FO")
        #df1.to_sql('nse_cm', conn, if_exists='append', index=False)
        records = []
        chunk_size = 100
        for start in range(0, len(df1), chunk_size):
            chunk = df1.iloc[start:start+chunk_size]
            records = []
            for _, r in chunk.iterrows():
                records.append((
                    r['TradDt'],
                    r['TckrSymb'],
                    r['XpryDt'],
                    r['OptnTp'],
                    r['StrkPric'],
                    r['OpnPric'],
                    r['HghPric'],
                    r['LwPric'],
                    r['ClsPric'],
                    r['LastPric'],
                    r['PrvsClsgPric'],
                    r['UndrlygPric'],
                    r['TtlTradgVol'],
                    r['TtlTrfVal'],
                    datetime.now(),
                    r['TtlNbOfTxsExctd'],
                    r['SttlmPric'],
                    r['OpnIntrst'],
                    r['ChngInOpnIntrst'],
                    r['TtlNbOfTxsExctd'],
                    r['NewBrdLotQty']
                    
                ))
            fo_cur.executemany(
                "INSERT INTO nsefo (dt, sym, expdt, typ, stk, opn, hgh, low, cls, lst, pclose, cash,tqty, tval, ts, trd, stp, oi, chg_oi, txn, lot) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,?, ?,?, ?, ?, ?)",
                records
            )
        fo_conn.commit()
        nse_cur.execute("UPDATE filesmaster SET norec=?, uload=? WHERE fname=?", (norec, 'Y', row['fname']))
        nse_conn.commit()

        print(f"upload file : {row['fname']} no of records: {norec}")
    if ftype == 'cm':
        print("enter in CM")
        #df1.to_sql('nse_cm', conn, if_exists='append', index=False)
        records = []
        chunk_size = 100
        for start in range(0, len(df1), chunk_size):
            chunk = df1.iloc[start:start+chunk_size]
            records = []
            for _, r in chunk.iterrows():
                records.append((
                    r['TradDt'],
                    r['TckrSymb'],
                    r['SctySrs'],
                    r['OpnPric'],
                    r['HghPric'],
                    r['LwPric'],
                    r['ClsPric'],
                    r['LastPric'],
                    r['PrvsClsgPric'],
                    r['TtlTradgVol'],
                    r['TtlTrfVal'],
                    datetime.now(),
                    r['TtlNbOfTxsExctd']
                ))
            nse_cur.executemany(
                "INSERT INTO nsecm (dt, sym, series, opn, hgh, low, cls, lst, pclose, tqty, tval, ts, trd) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                records
            )
        nse_conn.commit()
        nse_cur.execute("UPDATE filesmaster SET norec=?, uload=? WHERE fname=?", (norec, 'Y', row['fname']))
        nse_conn.commit()
        print(f"upload file : {row['fname']} no of records: {norec}")
else:
    print(f"Skipping file {row['fname']} of type {row['ftype']}")
#closing the program
nse_conn.close()
fo_conn.close()