import pandas as pd
import numpy as np
from datetime import datetime
import srv_mysql as sdata

cn = sdata.getEngine()

sym, stk = 'COFORGE', 1740
opt,stdt='PE','26-Dec-25'
exp1,exp2='30-Dec-25','27-Jan-26' 
#exp1,exp2='30-Mar-26','28-Apr-26'

leg1 = {'sym': sym, 'expdt': exp1, 'opt': opt, 'stk': stk, 'act': 'Sell', 'dt': stdt, 'w': 'opn'}
leg2 = {'sym': sym, 'expdt': exp2, 'opt': opt, 'stk': stk, 'act': 'Buy',  'dt': stdt, 'w': 'opn'}

def toSqlDate(d):
    return datetime.strptime(d, '%d-%b-%y').strftime('%Y-%m-%d')

def fetchLegData(leg):
    """Fetch all rows for a leg from entry date onwards, ordered by dt."""
    sym   = leg['sym']
    expdt = toSqlDate(leg['expdt'])
    opt   = leg['opt']
    stk   = leg['stk']
    entry_dt = toSqlDate(leg['dt'])
    w     = leg['w']

    query = f"""
        SELECT dt, {w} AS price, lot
        FROM tblfo
        WHERE sym   = '{sym}'
          AND opt   = '{opt}'
          AND stk   = {stk}
          AND expdt = '{expdt}'
          AND dt   >= '{entry_dt}'
        ORDER BY dt
    """
    df = pd.read_sql(query, cn)
    df['dt'] = pd.to_datetime(df['dt'])
    return df

def calcPL(df, act):
    """
    Entry price = first row price.
    Daily P&L = (entry - price)*lot for Sell, (price - entry)*lot for Buy.
    """
    entry_price = df.iloc[0]['price']
    sign = -1 if act == 'Buy' else 1   # Sell profits when price falls
    df = df.copy()
    df['entry_price'] = entry_price
    df['pl'] = (entry_price - df['price']) * df['lot'] * sign * -1
    # Sell: profit = entry - current  → sign=1 → pl = (entry-price)*lot
    # Buy:  profit = current - entry  → sign=-1 → pl = -(entry-price)*lot = (price-entry)*lot
    df['pl'] = (df['price'] - entry_price) * df['lot'] * (1 if act == 'Buy' else -1)
    return df

# --- fetch data for both legs ---
df1 = fetchLegData(leg1)
df2 = fetchLegData(leg2)

if df1.empty or df2.empty:
    print("No data found for one or both legs.")
else:
    entry1 = df1.iloc[0]['price']
    entry2 = df2.iloc[0]['price']
    print(f"Entry  leg1 ({leg1['act']} {leg1['opt']} {leg1['expdt']}): {entry1}")
    print(f"Entry  leg2 ({leg2['act']} {leg2['opt']} {leg2['expdt']}): {entry2}")
    print()

    df1 = calcPL(df1, leg1['act']).rename(columns={'price': 'price1', 'pl': 'pl1', 'lot': 'lot1', 'entry_price': 'ep1'})
    df2 = calcPL(df2, leg2['act']).rename(columns={'price': 'price2', 'pl': 'pl2', 'lot': 'lot2', 'entry_price': 'ep2'})

    merged = pd.merge(df1[['dt', 'price1', 'pl1']], df2[['dt', 'price2', 'pl2']], on='dt', how='outer').sort_values('dt')
    merged['pl1']    = merged['pl1'].fillna(0)
    merged['pl2']    = merged['pl2'].fillna(0)
    merged['pl_tot'] = merged['pl1'] + merged['pl2']

    pd.set_option('display.float_format', '{:.2f}'.format)
    pd.set_option('display.max_rows', 200)
    print(merged[['dt', 'price1', 'pl1', 'price2', 'pl2', 'pl_tot']].to_string(index=False))
    print()
    print(f"Final P&L  leg1: {merged['pl1'].iloc[-1]:.2f}")
    print(f"Final P&L  leg2: {merged['pl2'].iloc[-1]:.2f}")
    print(f"Total  P&L     : {merged['pl_tot'].iloc[-1]:.2f}")
