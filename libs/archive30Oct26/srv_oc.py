import srv_mysql as aq
import pandas as pd
eng = aq.getEngine()

oc_def = {
    'sym':'nse symbol',
    'dt':'date of option chain data',
    'tm':'time of option chain data',
    'expdt':'expiry date',
    'ltt_call':'last traded time for call option',
    'ltp_call':'last traded price for call option',
    'stk':'stock price',    
    'ltp_put':'last traded price for put option',
    'ltt_put':'last traded time for put option',
    'oi_call':'open interest for call option',
    'chnge_oi_call':'change in open interest for call option',
    'totbq_call':'total buy quantity for call option',
    'totsq_call':'total sell quantity for call option',
    'oi_put':'open interest for put option',
    'chnge_oi_put':'change in open interest for put option',
    'totbq_put':'total buy quantity for put option',
    'totsq_put':'total sell quantity for put option',
    'spot_price':'spot price',
    'remark':'remark',
    'oi_rank_call':'open interest rank for call option', 
    'oi_rank_put':'open interest rank for put option',
    'oi_rank_put':'open interest rank for put option'
}

oc_from_db = {
    'id': 'primary key',
    'dt': 'date of option chain data',
    'sym': 'nse symbol',
    'cont': 'contract name',
    'lot': 'lot size',
    'pp': 'price per lot',
    'expdt': 'expiry date',
    'stk': 'strike',
    'opt': 'option type',
    'opn': 'open price',
    'hgh': 'highest price',
    'low': 'lowest price',
    'cls': 'closing price',
    'lst': 'last traded price',
    'pcls': 'previous closing price',
    'cash': 'cash component',
    'stlcls': 'settlement price',
    'oi': 'open interest',
    'chg_oi': 'change in open interest',
    'tvol': 'total volume',
    'tval': 'total value',
    'notrn': 'number of trades',
    'pl': 'profit/loss',
    'dis': 'disbursement',
    'oprem': 'option premium',
    'cprem': 'call option premium',
    'calc': 'is calculated done for the raw or not',
    'copn': 'cash  price',
    'ccls' : 'cash settlement price',
}
sym="NIFTY"
expdt="2026-06-30"
dt="2026-04-17"
df = pd.read_sql('select * from tblfo where sym=\'{}\' and expdt=\'{}\' and dt=\'{}\''.format(sym, expdt, dt), eng)
#print(df.columns)
#print(df.iloc[0])
print(df.head())

df_call = df[df['opt'] == 'CE'].copy()
df_put  = df[df['opt'] == 'PE'].copy()

df_call = df_call.rename(columns={
    'stk': 'stk',
    'lst': 'ltp_call',
    'oi': 'oi_call',
    'chg_oi': 'chnge_oi_call',
    'tvol': 'totbq_call',   # adjust if needed
})

df_put = df_put.rename(columns={
    'stk': 'stk',
    'lst': 'ltp_put',
    'oi': 'oi_put',
    'chg_oi': 'chnge_oi_put',
    'tvol': 'totbq_put',   # adjust if needed
})

oc_df = pd.merge(
    df_call,
    df_put,
    on=['sym', 'expdt', 'stk'],
    suffixes=('_call', '_put')
)

oc_df_final = pd.DataFrame({
    'sym': oc_df['sym'],
    'dt': oc_df['dt_call'],
    'tm': None,  # if not available
    'expdt': oc_df['expdt'],
    
    'stk': oc_df['stk'],
    
    'ltp_call': oc_df['ltp_call'],
    'oi_call': oc_df['oi_call'],
    'chnge_oi_call': oc_df['chnge_oi_call'],
    
    'ltp_put': oc_df['ltp_put'],
    'oi_put': oc_df['oi_put'],
    'chnge_oi_put': oc_df['chnge_oi_put'],
    
    'spot_price': None,  # fill if available
    'remark': None
})

oc_df_final['oi_rank_call'] = oc_df_final['oi_call'].rank(ascending=False)
oc_df_final['oi_rank_put']  = oc_df_final['oi_put'].rank(ascending=False)

oc_df_final = oc_df_final.sort_values(by='stk')

print(oc_df_final.sort_values(by='oi_rank_call').head())
print(oc_df_final.sort_values(by='oi_rank_put').head())