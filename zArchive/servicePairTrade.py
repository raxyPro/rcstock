import pandas as pd
import math
import statistics
from sqlalchemy import create_engine

# import pandas as pd
# class PairTrade():
#     TradeName="James Bond"
#     PairDF = pd.DataFrame()
#     act1 =""
#     p1 =0
#     q1 = 0
#     act2 = ""
#     p2 = 0
#     q2 = 0
#     p1c = 0
#     pl1 = 0
#     p2c = 0
#     pl2 = 0
#     pltot = 0
#     def TradeEntry(self,i,t):
#         self.PairDF.at[i, 'EntryExit'] = f"Entry {t}"
#     def TradeExit(self,i,t):
#         self.PairDF.at[i, 'EntryExit'] = f"Exit {t}"


def StartTrade(df,i,i1,pTrade,mTrade,tCount):
    z = df.at[i, 'zs']
    d = df.at[i, 'data_dt']
    # print(z,d)
    if (z > 2 and (pTrade == False and mTrade==False)):
        # print(z,"Plus trade start")
        pTrade = True
        i1=i
        TradeEntry(df,i,tCount,pTrade,mTrade )
    if (z < -2 and (mTrade == False and pTrade==False)):
        # print(z, "Minus trade start")
        mTrade = True
        i1 = i
        TradeEntry(df,i, tCount,pTrade,mTrade)
    return i1,pTrade,mTrade,tCount

def StopTrade(df,i,i1,pTrade,mTrade,tCount):
    NextTrade=False
    z = df.at[i, 'zs']
    d = df.at[i, 'data_dt']
    if (pTrade and z < .2):
        pTrade = False
        if (z > 2 or z < -2):
            print(z, "Plus trade stop and Next Trade Can Start Same Day", tCount)
            NextTrade = True
        TradeExit(df,i, i1,tCount)
        tCount += 1
        # if newTrade==True:
        #    df=df.append(d,ignore_index=True)
        #    df.index.name="SNO"

    if (mTrade and z > -.2):
        mTrade = False
        if (z > 2 or z < -2):
            print(z, "Minus trade stop and Next Trade Can Start Same Day", tCount)
            NextTrade = True

        TradeExit(df,i, i1,tCount)
        tCount += 1
    #print(pTrade,mTrade)

    return i1, pTrade, mTrade, tCount,NextTrade

def TradeEntry(df,i,t,pTrade,mTrade):
    cap=1000000
    #act1, act2, p1, p2, q1, q2)
    t_start_row = i
    df.at[i, 'EntryExit'] = f"Entry {t}"
    if pTrade:
        act1 = "Sell"
        act2 = "Buy"
    if mTrade:
        act1 = "Buy"
        act2 = "Sell"
    p1 = df.at[i, 'p1']
    p2 = df.at[i, 'p2']
    q1 = round(cap / p1, 2)
    q2 = round(cap / p2, 2)
    df.at[i, 'Stock1'] = act1
    df.at[i, 'Stock2'] = act2
    df.at[i, 'Price1'] = p1
    df.at[i, 'Price2'] = p2
    df.at[i, 'Qty1'] = q1
    df.at[i, 'Qty2'] = q2

def TradeExit(df,i,i1, t):
    cap = 1000000
    t_end_row = i
    df.at[i, 'EntryExit'] = f"Exit {t}"
    p1c = df.at[i, 'p1']
    p2c = df.at[i, 'p2']
    pl1 = 0
    pl2 = 0
    act1=df.at[i1,"Stock1"]
    p1=df.at[i1,"p1"]
    p2 = df.at[i1, "p2"]
    q1=df.at[i1,"Qty1"]
    q2 = df.at[i1, "Qty2"]
    if act1 == "Buy":
        pl1 = (p1c - p1) * q1
        pl2 = (p2 - p2c) * q2
    if act1 == "Sell":
        pl1 = (p1 - p1c) * q1
        pl2 = (p2c - p2) * q2
    pltot = pl1 + pl2
    df.at[i, 'Price1C'] = p1c
    df.at[i, 'Price2C'] = p2c
    df.at[i, 'PL1'] = pl1
    df.at[i, 'PL2'] = pl1
    df.at[i, 'TotPL'] = pltot

def doPairAnalysis(pcode,cname,sym1,sym2):
    print("Start Pair Analysis for ", pcode)
    start_date = '2020-01-01'
    end_date = '2021-03-19'

    tblname="tblyahoo"
    db = 'rcpro'
    sqlEngine = create_engine(f'mysql+pymysql://root:@127.0.0.1:3406/{db}', pool_recycle=3600)
    dbConnection = sqlEngine.connect()
    print("Connection Successfull")


    sql =f""" 
    sELECT d1.sym, d2.sym,d1.data_dt, d1.price_close as p1 , d2.price_close as p2 
    FROM tblyahoo d1 INNER JOIN tblyahoo d2 ON d1.data_dt = d2.data_dt
    where d1.sym='{sym1}' and d2.sym="{sym2}" and d1.data_dt > '2019-12-31'
    order by d1.data_dt
    """

    #global df
    df = pd.read_sql(sql, dbConnection)
    df1 = pd.DataFrame() #blank database to insert second trade
    df.index.name="SNO"
    index = df.index
    tot_row = len(index)
    #print(number_of_rows)
    #df['ratio'] = math.log(df['p1']/df['p2'])
    df['ratio'] = df.apply(lambda row: math.log10(row.p1/row.p2), axis=1)
    df['avg'] = df['ratio'].rolling(14).mean()
    df['std'] = df['ratio'].rolling(14).std()
    df['zs'] = (df['ratio']-df['avg'])/df['std']

    df['EntryExit'] = df['Trade'] = df['Stock1'] = df['Stock2'] = ''
    df['Price1'] = df['Qty1'] = df['Price2'] = df['Qty2'] = df['Price1C'] = df['PL1'] = 0
    df['Price2C'] = df['PL2'] = df['TotPL'] = 0


    pTrade=False
    mTrade = False
    tCount=1
    i1 = 0

    for  i in range(0,tot_row):
        i1,pTrade,mTrade,tCount=StartTrade(df,i,i1,pTrade,mTrade,tCount)
        #print(i,i1,pTrade,mTrade)
        i1,pTrade,mTrade,tCount,NextTrade=StopTrade(df,i,i1,pTrade,mTrade,tCount)
        if NextTrade==True:
            print("going for next trade")
            add_r = df.loc[i].to_dict()
            #print(add_r)
            add_r['Trade'] = "Same Day New Trade"
            #print(df.shape)
            df=df.append(add_r,ignore_index=True)
            df.index.name="SNO"
            r, c = df.shape
            i1, pTrade, mTrade, tCount = StartTrade(df, r-1, i1, pTrade, mTrade, tCount)
            #print(i1)
        #print(i,i1, pTrade, mTrade)
    df = df.sort_values(by=['data_dt','SNO'])
    #df = df.sort(['data_dt'], ascending=[1])
    df.to_csv(cname)

    print("Total Trade", len(df.query('TotPL > 0')))
    p = "{:,}".format(df['TotPL'].sum().round(2))
    print("Total Profit", p)
    p = "{:,}".format(df['TotPL'].max().round(2))
    print("Total Max Profit", p)
    p = "{:,}".format(df['TotPL'].min().round(2))
    print("Total Max Loss", p)
    print("Stop Pair Analysis for ", pcode )
    dbConnection.close()


def doCorr():
    import pandas as pd
    import numpy as np
    import datetime as dt
    import yfinance as yf


    def f(x):
        print(x.any())
        return x
    #data=["TVSMOTOR.NS","BOSCHLTD.NS","EXIDEIND.NS","AMARAJABAT.NS","MRF.NS","MOTHERSUMI.NS","M&M.NS","BAJAJ-AUTO.NS","ASHOKLEY.NS","EICHERMOT.NS","BALKRISIND.NS","TATAMOTORS.NS","HEROMOTOCO.NS","BHARATFORG.NS","MARUTI.NS","ESCORTS.NS"]
    data=["TCS.NS","WIPRO.NS","INFY.NS","HCLTECH.NS","TECHM.NS","COFORGE.NS"]
    stock = yf.download(data, start="2020-03-01", end="2021-03-21")
    stock.to_csv('stock.csv')
    month =stock['Close'].corr()
    month.to_csv("corr.csv")
    df=month.replace(1,0)
    print(df.to_numpy().max())