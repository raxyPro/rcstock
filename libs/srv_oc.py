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
expdt="2026-04-28"
df = pd.read_sql('select * from tblfo where sym=\'{}\' and expdt=\'{}\''.format(sym, expdt), eng)
print(df.columns)
print(df.iloc[0])