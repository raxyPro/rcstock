#pip install StockStats
#https://pythondata.com/stockstats-python-module-various-stock-market-statistics-indicators/

import sys
import datetime as dt
print("Starting " + sys.argv[0] + str(dt.datetime.now()) )
import pandas as pd
import pandas_datareader.data as web
print("loaded pandas library " +  str(dt.datetime.now()) )
import nseConf as nc

import matplotlib.pyplot as plt
from matplotlib import style

stock_df = Sdf.retype(data)
data['rsi']=stock_df['rsi_14']