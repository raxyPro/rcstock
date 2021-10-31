#https://pypi.org/project/yahoo-finance/
#pip install yahoo-finance

from pandas_datareader import data
import matplotlib.pyplot as plt
import pandas as pd
from yahoo_finance import Share
from yahoo_finance import Currency


tickers=['^NSEI','^NSEBANK']
#tickers=['^SBIN.NS','RELIANCE.NS']

start_date = '2019-01-01'
end_date = '2019-10-10'
f = data.DataReader(tickers, 'yahoo',start_date,end_date)
print(f)
#yahoo = Share('YHOO')
#print (yahoo.get_open())
#print (yahoo.get_price())
#print (yahoo.get_trade_datetime())

#eur_pln = Currency('EURPLN')
#print (eur_pln.get_bid())