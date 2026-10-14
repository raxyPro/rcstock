#!pip install yfinance
#!pip install mplfinance


from datetime import datetime
import yfinance as yf
import mplfinance as mpf
import pandas as pd

start_date = datetime(2021, 1, 1)
end_date = datetime(2021, 10, 20)

"""
data = yf.download('AAPL', start=start_date, end=end_date)
mpf.plot(data,type='candle',mav=(3,6,9),volume=True,show_nontrading=True)
"""

"""
data = yf.download('EURUSD=X', start=start_date, end=end_date)
data.head()
"""
ticker = yf.Ticker('AMZN')
corp_info = {k: v for k, v in ticker.info.items() if k in ['sector', 'industry', 'fullTimeEmployees', 'city', 'state', 'country', 'exchange', 'shortName', 'longName']}
df_info = pd.DataFrame.from_dict(corp_info, orient='index', columns=['AAPL'])
print(df_info)
""""""

"""
from yahoo_fin import stock_info
df_balance_sheet = stock_info.get_balance_sheet('AMZN')
print(df_balance_sheet)
"""
"""
sd = datetime(2021, 10, 21)
ed = datetime(2021, 10, 21)
df = yf.download(tickers='RELIANCE.NS', start=sd, end=ed, interval="1h")
mpf.plot(df,type='candle',mav=(3,6,9),volume=True)
"""

import pandas as pd
import pandas_datareader as pdr
import mplfinance as mpf
ts = pdr.av.time_series.AVTimeSeriesReader('AMZN', api_key='YOUR_FREE_API_KEY')
df = ts.read()
df.index = pd.to_datetime(df.index, format='%Y-%m-%d')
mpf.plot(df,type='candle',mav=(3,6,9),volume=True,show_nontrading=True)