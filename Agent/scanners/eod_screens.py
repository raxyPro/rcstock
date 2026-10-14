# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------
#end of the day analysis of stocks
#combine all files and then run the analysis
#identify all time high stocks

import sqlite3
import srv_config as ac
import pandas as pd
import os
from datetime import datetime, date

current_date="04-Nov-25"
current_date = datetime.strptime(current_date, '%d-%b-%y').date()
nse_db=True

stock_to_load="nse500"
syms=[]
if stock_to_load=="nse500":
    syms=pd.read_csv(ac.data_dir+"\\master\\ind_nifty500list.csv")['Symbol'].tolist()
if stock_to_load=="fo":
    syms=pd.read_csv(ac.data_dir+"\\master\\fo_209stocks.csv")['symbol'].tolist()
#dhan db has data till 12th sep 2025
#print(syms)
#exit(1)

if current_date <= date(2025, 9, 12):
    nse_db=False

print(ac.pc)

def load_data_sets():
    # Load EOD data from Dhan DB and NSE DB
    start_time= ac.start_tracker("Starting Data Load")

    def getdhandb(syms):
        
        #
        READ_FROM_DISK=True
        if READ_FROM_DISK and os.path.exists(ac.temp_dir+"dhandb.csv"):
            print("Loading Dhan DB from disk cache")
            df=pd.read_csv(ac.temp_dir+"dhandb.csv")
            return df
        
        # Load DB
        dhan_db = ac.data_dir + "bhav\\" + f"{ac.pc}\\dhan_cash.db"
        if os.path.exists(dhan_db) == False:
            print("DB file not found:", dhan_db )
            exit(1)
        print(dhan_db)
        conn = sqlite3.connect(dhan_db)

        # Load data
        #qry = "SELECT dt,sym,opn,hgh,low,cls,lst,pcls as pclose,tvol,tval,notrn,dt_num FROM tbldhan where sym='RELIANCE' ORDER BY sym, dt"
        qry = "SELECT dt,sym,opn,hgh,low,cls,lst,pcls as pclose,tvol,tval,notrn,dt_num FROM tbldhan "
        if syms is not None and len(syms) > 0:
            qry = "SELECT dt,sym,opn,hgh,low,cls,lst,pcls as pclose,tvol,tval,notrn,dt_num FROM tbldhan where sym in ({})".format(",".join(["'{}'".format(sym) for sym in syms]))
            

        df = pd.read_sql_query(qry, conn)
        df.to_csv(ac.temp_dir+"dhandb.csv", index=False)
        return df

    df_dhan=getdhandb(syms)


    def getnsedb(syms):

        nse_db=ac.data_dir + "bhav\\" + f"{ac.pc}\\nse_cash.db"
        
        if os.path.exists(nse_db) == False:
            print("DB file not found:", nse_db )
            exit(1)
        print(nse_db)
        conn = sqlite3.connect(nse_db)

        if syms is not None and len(syms) > 0:
            qry = "SELECT dt,sym,opn,hgh,low,cls,lst,pclose,tqty as tvol,tval,trd as notrn FROM nsecm where series='EQ' and sym in ({})".format(",".join(["'{}'".format(sym) for sym in syms]))
        else:
            qry = "SELECT dt,sym,opn,hgh,low,cls,lst,pclose,tqty as tvol,tval,trd as notrn FROM nsecm where series='EQ'"
        df = pd.read_sql_query(qry, conn)
        #print(df.query('sym=="RELIANCE"').tail(20))
        df['dt_num'] = pd.to_datetime(df['dt']).dt.strftime('%Y%m%d').astype(int)
        #df['dt'] = pd.to_datetime(df['dt']).dt.strftime('%Y%m%d')
        df = df[df['dt_num'] > 20250912].reset_index(drop=True)
        print("NSE DB records loaded:", len(df))
        return df
        #mask = df['sym'] == 'RELIANCE'
        #print(df[mask].head(20).sort_values('dt_num', ascending=True))
        #exit(1)

    if nse_db:
        df_nse=getnsedb(syms)
        df = pd.concat([df_dhan, df_nse], ignore_index=True)
    else:
        df = df_dhan

    df['date'] = pd.to_datetime(df['dt'])
    df.to_csv(ac.temp_dir+"eod_data.csv", index=False)
    end_time= ac.end_tracker(start_time, "Data Loaded")

        
        
    df = df.sort_values(['sym', 'date'])

    df['week_no'] = df['date'].dt.isocalendar().year.astype(str) + "-" + df['date'].dt.isocalendar().week.astype(str).str.zfill(2)
    start_time = ac.start_tracker("Starting Weekly aggregation")
    # Weekly aggregation using week_no and first day of week
    df_week = (
        df.groupby(['sym', 'week_no'])
        .apply(lambda g: pd.Series({
            'week_no': g['week_no'].iloc[0],     # ISO week number
            'week': g['date'].iloc[0],           # first trading day of week
            'date': g['date'].iloc[-1],          # last trading day of week
            'sym': g['sym'].iloc[0],
            'opn': g['opn'].iloc[0],             # first open of week
            'cls': g['cls'].iloc[-1],            # last close of week
            'hgh': g['hgh'].max(),               # highest high of week
            'low': g['low'].min(),               # lowest low of week
            'lst': g['lst'].iloc[-1],            # last price
            'pclose': g['pclose'].iloc[0],       # first pclose
            'tvol': g['tvol'].sum(),             # total volume
            'tval': g['tval'].sum(),             # total value
            'notrn': g['notrn'].sum(),           # total trades
            'dt_num': g['dt_num'].iloc[-1]       # last dt_num
        }))
        .reset_index(drop=True)
    )
    df_week.to_csv(ac.temp_dir+"weekly_data.csv", index=False)
    end_time = ac.end_tracker(start_time, "Finished Weekly aggregation")
    #print(df.tail(20))
    #exit(1)

    print("✅ Weekly data saved to weekly_data.csv")
    print(df_week.tail(20))

    start_time = ac.start_tracker("Starting Monthly aggregation")
    # Monthly aggregation: last close of each month per symbol
    # Create a column 'month_no' in df: month number (1-12)
    df['month_no'] = df['date'].dt.year.astype(str) + "-" + df['date'].dt.month.astype(str).str.zfill(2)

    # Get first day of each month per symbol

    df_month = (
        df.sort_values(['sym', 'date'])
            .groupby(['sym', 'month_no'])
            .apply(lambda g: pd.Series({
                'month_no': g['month_no'].iloc[0],     # month number
                'month': g['date'].iloc[0],           # first trading day of month
                'date': g['date'].iloc[-1],            # last trading day of month
                'sym': g['sym'].iloc[0],
                'opn': g['opn'].iloc[0],               # first open of month
                'cls': g['cls'].iloc[-1],              # last close of month
                'hgh': g['hgh'].max(),                 # highest high of month
                'low': g['low'].min(),                 # lowest low of month
                'lst': g['lst'].iloc[-1],              # last price of month
                'pclose': g['pclose'].iloc[0],         # first previous close of month
                'tvol': g['tvol'].sum(),               # total volume of month
                'tval': g['tval'].sum(),               # total value of month
                'notrn': g['notrn'].sum(),             # total trades of month
                'dt_num': g['dt_num'].iloc[-1]         # last dt_num of month
            }))
            .reset_index(drop=True)
    )
    df_month.to_csv(ac.temp_dir+"monthly_data.csv", index=False)
    print("✅ Monthly data saved to monthly_data.csv")

    end_time = ac.end_tracker(start_time, "Finished Monthly aggregation")

# --- ath Calculations ---

def calc_ath():
    # Calculate all-time high (ATH) for each symbol
    start_time = ac.start_tracker("Starting ATH Tracker")
    df = pd.read_csv(ac.temp_dir + "eod_data.csv", parse_dates=['date'])
    df = df.sort_values(['sym', 'date']).reset_index(drop=True)

    results = []
    for sym, group in df.groupby('sym'):
        g = group.sort_values('date').reset_index(drop=True)
        if g.empty:
            continue
        last_date = pd.to_datetime(g['date'].iloc[-1])
        last_price = g['cls'].iloc[-1]

        # ATH (highest close) and its date
        ath_idx = g['cls'].idxmax()
        ath_row = g.loc[ath_idx]
        ath_date = pd.to_datetime(ath_row['date'])
        ath_price = ath_row['cls']

        # Difference from ATH in percent (positive if current > ATH)
        if ath_price and ath_price != 0:
            diff_pct = round((last_price - ath_price) / ath_price * 100, 2)
        else:
            diff_pct = None

        results.append({
            'sym': sym,
            'ath_date': ath_date.strftime('%Y-%m-%d'),
            'ath_price': ath_price,
            'last_date': last_date.strftime('%Y-%m-%d'),
            'last_price': last_price,
            'diff_pct_from_ath': diff_pct
        })

    results_df = pd.DataFrame(results)
    results_df.to_csv(ac.temp_dir + "ath_results.csv", index=False)
    end_time = ac.end_tracker(start_time, "Ending ATH Tracker")
    print("✅ ATH results saved to ath_results.csv")

    


if __name__ == "__main__":
    #load_data_sets()
    calc_ath()
    exit(1)
    # Start tracking

    # Calculating all time high 
    # Process each symbol
    df=pd.read_csv(ac.temp_dir+"eod_data.csv")
    #print(df['sym'].unique(), "symbols found")
    #exit(1)

    start_time = ac.start_tracker("Starting ATH Tracker")
    results = []
    for sym, group in df.groupby('sym'):
        group = group.sort_values('date').reset_index(drop=True)
        group['date'] = pd.to_datetime(group['date'])
        last_close = group['cls'].iloc[-1]
        max_close = group['cls'].max()
        max_close_idx = group['cls'].idxmax()
        high_date = group.loc[max_close_idx, 'date']
        today = group['date'].iloc[-1]
        high_no_days = (today - high_date).days

        results.append({
            'sym': sym,
            'highdate': high_date.strftime('%Y-%m-%d'),
            'high_price': max_close,
            'high_no_days': high_no_days
        })

    # Convert to DataFrame for output or further analysis
    results_df = pd.DataFrame(results)

    # End tracking
    end_time = ac.end_tracker(start_time, "Ending ATH Tracker")

    # Save output
    pd.set_option("display.max_rows", None)
    results_df.to_csv(ac.temp_dir + "ath_results.csv", index=False)
    print("✅ ATH results saved to ath_results.csv")

    #calculate monthly gainer 
    # Pivot monthly data to have each symbol as row and each yyyy-mm as column, values as last close
    monthly_df = pd.read_csv(ac.temp_dir + "monthly_data.csv")
    pivot_df = monthly_df.pivot(index='sym', columns='month_no', values='cls')

    # Calculate monthly gain: (current_month_close - previous_month_close) / previous_month_close
    gain_df = pivot_df.pct_change(axis=1) * 100  # percentage gain

    # Optionally, save the gain DataFrame
    gain_df.to_csv(ac.temp_dir + "monthly_gains.csv")
    print("✅ Monthly gains saved to monthly_gains.csv")

    # Analyze: 5%+ gain followed by 5%+ loss, then next candle positive return
    analysis_results = []
    for sym in gain_df.index:
        gains = gain_df.loc[sym].dropna().values
        count = 0
        total = 0
        for i in range(len(gains) - 2):
            if gains[i] >= 5 and gains[i+1] <= -5:
                total += 1
                if gains[i+2] > 0:
                    count += 1
        analysis_results.append({
            'sym': sym,
            'total_patterns': total,
            'next_candle_positive': count,
            'success_rate': (count / total * 100) if total > 0 else None
        })
    analysis_df = pd.DataFrame(analysis_results)
    analysis_df.to_csv(ac.temp_dir + "gain_loss_next_candle_analysis.csv", index=False)
    print("✅ Gain-loss-next-candle analysis saved to gain_loss_next_candle_analysis.csv")

    # Identify stocks with bullish 20SMA crossover after 3 candles below 20SMA

    df = pd.read_csv(ac.temp_dir + "eod_data.csv")
    df['date'] = pd.to_datetime(df['date'])

    results = []

    for sym, group in df.groupby('sym'):
        group = group.sort_values('date').reset_index(drop=True)
        group['20sma'] = group['cls'].rolling(window=20).mean()

        # Loop from index 20 (first valid 20SMA) to end
        for i in range(20, len(group)):
            # Previous 3 closes below previous 20SMA
            prev_3_below = all(
                group.loc[i-j, 'cls'] < group.loc[i-j, '20sma']
                for j in range(1, 4)
            )
            # Current close crosses above 20SMA
            bullish_cross = (
                group.loc[i, 'cls'] > group.loc[i, '20sma'] and
                group.loc[i-1, 'cls'] < group.loc[i-1, '20sma']
            )
            if prev_3_below and bullish_cross:
                results.append({
                    'sym': sym,
                    'date': group.loc[i, 'date'].strftime('%Y-%m-%d'),
                    'close': group.loc[i, 'cls'],
                    '20sma': group.loc[i, '20sma']
                })

    bullish_df = pd.DataFrame(results)
    bullish_df.to_csv(ac.temp_dir + "bullish_20sma_crossover.csv", index=False)
    print("✅ Bullish 20SMA crossover results saved to bullish_20sma_crossover.csv")

