#https://www.learndatasci.com/tutorials/python-finance-part-yahoo-finance-api-pandas-matplotlib/
'''
from googlefinance import getQuotes
import json
print (json.dumps(getQuotes('AAPL'), indent=2))
'''

#pip install pandas_datareader
#pip install matplotlib
from pandas_datareader import data
import matplotlib.pyplot as plt
import pandas as pd

tickers = ['AAPL', 'MSFT', '^GSPC']
start_date = '2010-01-01'
end_date = '2020-11-21'
panel_data = data.DataReader('RELIANCE.NS', 'yahoo', start_date, end_date)
print(type(panel_data))
print(panel_data.index)
#panel_data.to_frame().head(9)


print(panel_data.tail(10))