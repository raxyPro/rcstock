#!/usr/bin/python

import os, sys
import pandas as pd

# Open a file
path=r"C:\Users\Rampal\OneDrive\StockData\2019"
dirs = os.listdir( path )

# This would print all the files and directories

l=[]
i=0;
for file in dirs:
    i=i+1
    if i>10:
        break
    if file.endswith(".csv"):
       #print (file)
       fl = path + "\\" + file
       fo = pd.read_csv(fl)
       l.append(fo)
#print(l)
df = pd.concat(l, axis=0, ignore_index=True)
#df.shape
df