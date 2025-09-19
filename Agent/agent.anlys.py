#find mutlbegget stock
import sqlite3, agent_config as ac
import pandas as pd

dhan_db="C:\\Users\\Hp\\ramsc-od\\OneDrive\\Data\\temp\\dhan.db"
import srv_db as sdb


start_time = ac.start_tracker("data load starated ")

conn = sqlite3.connect(dhan_db)
#conn.execute("CREATE INDEX IF NOT EXISTS idex_sym ON tblcm(sym,dt);")
#conn.commit()
# Add a numeric date field (dt_num) by removing dashes from 'dt' and cast to integer
#df2 = pd.read_sql_query("SELECT count(*) FROM tblcm order by dt", conn)

#print(df2)
#Index(['id', 'dt', 'sym', 'ss', 'opn', 'hgh', 'low', 'cls', 'lst', 'pcls','stlcls', 'tvol', 'tval', 'notrn', 'dt_num'],
# Get top gainers from 2025-01-01 to 2025-09-12
df2 = pd.read_sql_query("select * from tbldhan where sym='DIXON' order by dt_num", conn)
# Create monthly aggregated dataframe: first and last row per month
def get_agg(df, per):
    """
    Aggregate OHLCV data for a given period (e.g., '1M', '3M', '6M').
    :param df: DataFrame with columns ['dt', 'sym', 'opn', 'cls', 'hgh', 'low', 'lst', 'pcls', 'stlcls', 'tvol', 'tval', 'notrn', 'dt_num']
    :param per: String period, e.g., '1M', '3M', '6M'
    :return: Aggregated DataFrame
    """
    df = df.copy()
    df['dt'] = pd.to_datetime(df['dt'])
    df = df.sort_values('dt')
    period_months = int(per.rstrip('M'))

    # Assign a period group based on the number of months
    base_month = df['dt'].dt.year.min() * 12 + df['dt'].dt.month.min()
    df['period_group'] = ((df['dt'].dt.year * 12 + df['dt'].dt.month - base_month) // period_months)

    # For each period group, get the first and last row, and aggregate as needed
    def agg_period(group):
        first = group.iloc[0]
        last = group.iloc[-1]
        agg = {
            'month': first['dt'].to_period('M'),  # Use first date's month for label
            'dt_first': first['dt'],
            'dt_last': last['dt'],
            'sym': first['sym'],
            'opn': first['opn'],
            'cls': last['cls'],
            'hgh': group['hgh'].max(),
            'low': group['low'].min(),
            'lst': last['lst'],
            'pcls': first['pcls'],
            'stlcls': last['stlcls'],
            'tvol': group['tvol'].sum(),
            'tval': group['tval'].sum(),
            'notrn': group['notrn'].sum(),
            'dt_num_first': first['dt_num'],
            'dt_num_last': last['dt_num']
        }
        return pd.Series(agg)

    agg_df = df.groupby('period_group').apply(agg_period).reset_index(drop=True)

    # Set previous period's close as 'pcls'
    agg_df['pcls'] = agg_df['cls'].shift(1)
    # For the first period, keep original pcls if available, else use opn
    if pd.isnull(agg_df.loc[0, 'pcls']):
        agg_df.loc[0, 'pcls'] = agg_df.loc[0, 'opn']

    # Add a representative 'month' column for compatibility
    agg_df['month'] = pd.to_datetime(agg_df['dt_first']).dt.to_period('M')

    return agg_df

monthly_df = get_agg(df2,"6M")
print(monthly_df)
# Calculate monthly gain
monthly_df['gn'] = monthly_df['cls'] - monthly_df['pcls']
monthly_df['gn_p'] = (monthly_df['cls'] - monthly_df['pcls']) / monthly_df['pcls'] * 100

# Extract year and month as separate columns
monthly_df['year'] = monthly_df['month'].dt.year
monthly_df['month_num'] = monthly_df['month'].dt.month

# Display only required columns
result = monthly_df[['sym', 'year', 'month_num','pcls', 'opn', 'cls', 'gn','gn_p']]
print(result.tail(20))

end_time=ac.end_tracker(start_time,"data load sucessfully")


