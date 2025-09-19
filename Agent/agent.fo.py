#-- this is market analysis
import os,time

import agent_config as ac
from datetime import date

cfg = ac.get_config()


tdt, pdt = ac.getTradeDates()


today = date.today()
print("Today:", today, "Trade Date:", tdt, "Prev Trade Date:", pdt)

import srv_db as sdb
import pandas as pd
import io
import sqlite3
from datetime import datetime

UPDATE_DATA = False
pdt=date(2025,9,16).strftime('%Y-%m-%d')
if UPDATE_DATA:
    #sql="select * from tblfo where dt='"+str(pdt.date())+"' and oi>0 and sym='NIFTY'"
    
    sql="select * from tblfo where dt='"+pdt+"'"
    #print(sql)
    res,df= sdb.getDF(sql)

    
    # Convert decimal.Decimal columns to float for SQLite compatibility
    for col in df.columns:
        if df[col].dtype == 'object' and df[col].apply(lambda x: isinstance(x, float) or isinstance(x, int)).all() == False:
            try:
                df[col] = df[col].astype(float)
            except Exception:
                pass

    conn = sqlite3.connect("nifty.db")
    df.to_sql("tblfo", conn, if_exists="replace", index=False)
    conn.close()

# later
conn = sqlite3.connect("nifty.db")
df2 = pd.read_sql_query("SELECT * FROM tblfo where oprem>0 and opt<>'XX' and sym='NIFTY'", conn)
conn.close()
# Later, you can read it back with:
# df = pd.read_csv(csv_path)

#print(df.columns)
allcolls=['id', 'dt', 'sym', 'cont', 'lot', 'pp', 'expdt', 'stk', 'opt', 'opn',
       'hgh', 'low', 'cls', 'lst', 'pcls', 'cash', 'stlcls', 'oi', 'chg_oi',
       'tvol', 'tval', 'notrn', 'pl', 'dis', 'oprem', 'cprem', 'calc', 'copn',
       'ccls', 'srank']
columns =[ 'sym', 'expdt', 'cash','stk', 'opt', 'opn', 'lst', 'oi','oprem','cprem','pl']
df2=df2[columns]


SHOW_GL=False
if SHOW_GL:
    df=df2.copy()
    # Filter for CE (Call) options where stk > cash and PE (Put) options where stk < cash
    #df = df[((df['opt'] == 'CE') & (df['stk'] > df['cash'])) | ((df['opt'] == 'PE') & (df['stk'] < df['cash']))]

    df = df2[((df['opt'] == 'CE') & (df['stk'] < df['cash'])) | ((df['opt'] == 'PE') & (df['stk'] > df['cash']))]

    # Print top 5 rows by 'pl' for each 'expdt'
    # Top 5 gainers (highest 'pl') for each 'expdt'
    top5_gainers = df.sort_values(['expdt', 'pl'], ascending=[True, False]).groupby('expdt').head(1)
    print("Top 5 Gainers for each expiry date:")
    print(top5_gainers)

    # Top 5 losers (lowest 'pl') for each 'expdt'
    top5_losers = df.sort_values(['expdt', 'pl'], ascending=[True, True]).groupby('expdt').head(1)
    print("\nTop 5 Losers for each expiry date:")
    print(top5_losers)

# Add 'dis' column: distance between cash and stk in % (relative to cash)
def calc_dis(row):
    if row['opt'] == 'CE' or row['opt'] == 'PE':
        try:
            return ((row['stk'] - row['cash']) / row['cash']) * 100
        except ZeroDivisionError:
            return None
    return None

df=df2.copy()

df['dis'] = df.apply(calc_dis, axis=1)

# Add 'd_to_e' column: days to expiry for CE and PE options
def calc_days_to_expiry(row):
    try:
        exp_date = pd.to_datetime(row['expdt'])
        trade_date = pd.to_datetime(tdt)
        return (exp_date - trade_date).days
    except Exception:
        return None

df['d2e'] = df.apply(lambda row: calc_days_to_expiry(row) if row['opt'] in ['CE', 'PE'] else None, axis=1)
# Add 'ppd' column: premium per day (cprem / d2e), handle division by zero or NaN
def calc_ppd(row):
    try:
        if row['d2e'] and row['d2e'] > 0:
            return row['cprem'] / row['d2e']
        else:
            return None
    except Exception:
        return None

df['ppd'] = df.apply(calc_ppd, axis=1)


# Show all CE options with strike > 26000 and display all columns
print("\n Writing Candidates Call")

ce_w = df[
    (df['opt'] == 'CE')
    & (df['stk'] >= 27000)
    & (df['d2e'] > 0)
    & (pd.to_datetime(df['expdt'], errors='coerce').dt.year <= 2025)
].copy()
#ce_w = df[(df['opt'] == 'CE') & (df['stk']
ce_w.sort_values(by=['ppd'], ascending=[ False], inplace=True)
print(ce_w.head(20))

print("\n Writing Candidates Put")

ce_w = df[
    (df['opt'] == 'PE')
    & (df['stk'] <= 23000)
    & (df['d2e'] > 0)
    & (pd.to_datetime(df['expdt'], errors='coerce').dt.year <= 2025)
].copy()
#ce_w = df[(df['opt'] == 'CE') & (df['stk']
ce_w.sort_values(by=['ppd'], ascending=[ False], inplace=True)
print(ce_w.head(20))