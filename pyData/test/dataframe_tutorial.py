#get URL using request
import pandas as pd
import requests
import io

#url = "https://github.com/cs109/2014_data/blob/master/countries.csv"
url = "https://archives.nseindia.com/content/fo/fo_mktlots.csv"
s = requests.get(url).content
df=pd.read_csv(io.StringIO(s.decode('utf-8')),usecols=range(1,3))
#df.rename(index={1: "SNO"},inplace=True)
print(df)