#https://www.youtube.com/watch?v=2BrpKpWwT2A
#https://www.youtube.com/watch?v=0e-lsstqCdY
#https://www.youtube.com/watch?v=QAkOnV1-lIg

import datetime as dt
import matplotlib.pyplot as plt
from matplotlib import style
import pandas as pd
import pandas_datareader.data as web

style.use('ggplot')
start =  dt.datetime(2000,1,1)
end = dt.datetime(2019,9,24)

df = web.DataReader('RELIANCE.NS','yahoo',start,end)
df.to_csv('NIFTY50.CSV')
print ("Done")

#print(df.head(100))
#print(df)

#df = pd.read_csv('REL.CSV',parse_dates=True,index_col=0);
#df['100ma'] = df['Adj Close'].rolling(window=100).mean()
#df.dropna(inplace=True)
#df.plot
#plt.show()
#print(df.head(100))