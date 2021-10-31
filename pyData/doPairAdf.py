
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

plt.style.use('seaborn-darkgrid')


# standard imports
import warnings
warnings.filterwarnings('ignore')

import pandas as pd
import numpy as np
import datetime as dt
import yfinance as yf
import matplotlib.pyplot as plt
#import pyfolio as pf


from IPython.core.interactiveshell import InteractiveShell
InteractiveShell.ast_node_interactivity = "all"

pd.set_option('display.max_rows', None)


# standard finance DataFrame multiple assets

start = dt.datetime(2020,1,1).date()
end = dt.datetime(2021,3,31).date()


tickers=['ONGC.NS', 'GAIL.NS']

DF =pd.DataFrame()

for i in tickers:
    df = yf.download(i,start,end)[['Adj Close']]
    df.columns = [i]
    DF = pd.concat([DF,df],axis =1)

DF = DF.copy().round(5)


print(DF.shape)
print(DF)