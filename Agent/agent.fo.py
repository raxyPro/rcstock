#-- this is market analysis
import os,time,pandas as pd,io,sqlite3
import agent_config as ac
from datetime import date

tdt, pdt = ac.getTradeDates()
today = date.today()
print("Today:", today, "Trade Date:", tdt, "Prev Trade Date:", pdt)

UPDATE_DATA = True
fo_date=tdt.strftime('%Y-%m-%d')
if UPDATE_DATA:
    def calc_dis(row):
        if row['typ'] == 'CE' or row['typ'] == 'PE':
            try:
                return ((row['stk'] - row['cash']) / row['cash']) * 100
            except ZeroDivisionError:
                return None
        return None

    local_db_dir=ac.data_dir + "\\bhav\\" + ac.pc + "\\"
    conn_fo=sqlite3.connect(local_db_dir+'nse_fo.db')
    curfo=conn_fo.cursor()

    df=pd.read_sql_query(f"SELECT * FROM nsefo where dt='{fo_date}'", conn_fo)

    if df.empty:
        print("No data in nsefo table")
    else:
        print(df.columns)
    df['prem'] = df['lst'] 
    df['dis']=df.apply(calc_dis, axis=1)
    def calc_days_to_expiry(row):
        try:
            exp_date = pd.to_datetime(row['expdt'])
            trade_date = pd.to_datetime(tdt)
            return (exp_date - trade_date).days
        except Exception:
            return None

    df['d2e'] = df.apply(lambda row: calc_days_to_expiry(row) if row['typ'] in ['CE', 'PE'] else None, axis=1)

    def calc_ppd(row):
        try:
            if row['d2e'] and row['d2e'] > 0:
                return row['prem'] / row['d2e']
            else:
                return None
        except Exception:
            return None

    df['ppd'] = df.apply(calc_ppd, axis=1)

    df.to_csv(ac.temp_dir+"nse_fo.csv", index=False)
    conn_fo.close()
    print("data prepared successfully existinng now. restart program with update_data_flag as false")
    exit(1)
try:
    df= pd.read_csv(ac.temp_dir+"nse_fo.csv")
except Exception as e:
    print("Error reading CSV:", e)
    exit(1)

df2=df.copy()

allcolls=['id', 'dt', 'sym', 'cont', 'lot', 'pp', 'expdt', 'stk', 'opt', 'opn',
       'hgh', 'low', 'cls', 'lst', 'pcls', 'cash', 'stlcls', 'oi', 'chg_oi',
       'tvol', 'tval', 'notrn', 'pl', 'dis', 'oprem', 'cprem', 'calc', 'copn',
       'ccls', 'srank']
columns =[ 'sym', 'expdt', 'cash','stk', 'opt', 'opn', 'lst', 'oi','oprem','cprem','pl']
#df2=df2[columns]

pd.options.display.max_columns = None
pd.options.display.max_rows = 1000
pd.options.display.float_format = '{:.2f}'.format
#find out unique symbols
unique_syms = df2['sym'].unique()
print(f"Unique symbols count: {len(unique_syms)}")
sym='OFSS'
df2 = df2.query("sym == @sym and trd>0 and typ=='CE' and dis>4 and expdt=='2025-10-28'")
df2.sort_values(by=['expdt','stk'], ascending=[True,True], inplace=True)
columns = [ 'expdt', 'cash', 'stk', 'typ', 'opn', 'hgh', 'low', 'cls']
print(f"Data for symbol: {sym}, Rows: {len(df2)}")
#print(df2[columns].to_string(index=False))

# Find best short candidate with hedge for the given symbol and expiry
# Short candidate: highest premium (opn or cls), hedge: next higher strike

if len(df2) < 2:
    print("Not enough strikes to suggest hedge.")
else:
    # Sort by strike
    df2_sorted = df2.sort_values('stk')
    candidates = []
    for idx, short_row in df2_sorted.iterrows():
        # Find next higher strike for hedge
        hedge_row = df2_sorted[df2_sorted['stk'] > short_row['stk']].head(1)
        if not hedge_row.empty:
            hedge = hedge_row.iloc[0]
            expdt = short_row['expdt']
            cash = short_row['cash']
            stk_sell = short_row['stk']
            sell_price = short_row['cls']
            stk_buy = hedge['stk']
            buy_price = hedge['cls']
            risk_point = stk_buy - stk_sell
            reward_point = sell_price - buy_price
            rr = reward_point / risk_point if risk_point != 0 else None
            candidates.append({
                'expdt': expdt,
                'cash': cash,
                'stk_sell': stk_sell,
                'sell_price': sell_price,
                'stk_buy': stk_buy,
                'buy_price': buy_price,
                'risk_point': risk_point,
                'reward_point': reward_point,
                'risk_reward': rr
            })
    if candidates:
        df_candidates = pd.DataFrame(candidates)
        df_candidates = df_candidates.sort_values('risk_reward', ascending=False)
        print(df_candidates)
    else:
        print("No hedge candidates found.")




# Find Bull Call Spread candidates: Buy lower strike, Sell higher strike (opposite of short with hedge)
if len(df2) < 2:
    print("Not enough strikes to suggest bull call spread.")
else:
    # Sort by strike
    df2_sorted = df2.sort_values('stk')
    bull_spreads = []
    for idx, buy_row in df2_sorted.iterrows():
        # Find next higher strike for short leg
        sell_row = df2_sorted[df2_sorted['stk'] > buy_row['stk']].head(1)
        if not sell_row.empty:
            sell = sell_row.iloc[0]
            expdt = buy_row['expdt']
            cash = buy_row['cash']
            stk_buy = buy_row['stk']
            buy_price = buy_row['cls']
            stk_sell = sell['stk']
            sell_price = sell['cls']
            risk_point = buy_price - sell_price  # Net debit (amount paid)
            reward_point = stk_sell - stk_buy    # Max profit in points
            rr = reward_point / risk_point if risk_point != 0 else None
            bull_spreads.append({
                'expdt': expdt,
                'cash': cash,
                'stk_buy': stk_buy,
                'buy_price': buy_price,
                'stk_sell': stk_sell,
                'sell_price': sell_price,
                'net_debit': risk_point,
                'max_profit_point': reward_point,
                'reward_risk': rr
            })
    if bull_spreads:
        df_bull_spreads = pd.DataFrame(bull_spreads)
        df_bull_spreads = df_bull_spreads.sort_values('reward_risk', ascending=False)
        print("Bull Call Spread Candidates:")
        print(df_bull_spreads)
    else:
        print("No bull call spread candidates found.")
"""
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


# Add 'd_to_e' column: days to expiry for CE and PE options
# Add 'ppd' column: premium per day (cprem / d2e), handle division by zero or NaN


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

"""