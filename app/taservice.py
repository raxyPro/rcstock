#do Technical Analysis
#get Yahoo Data
#Calculate MA
#Calculate RSI

import pystock_conf as pConf
import pandas as pd
import math
import statistics
import pystock_conf as PYC
from  datetime import datetime

dfp=pd.DataFrame()
Alert = []
Alert.append("Bullish/BearishCross")
Alert.append("Bullish/BearishCross-clean Cross")
Alert.append("bull-then 20 cross")
Alert.append("bull-then 50 cross")
Alert.append("bull-then 20-50 cross")
Alert.append("WIX Candle at 20 SMA")
Alert.append("WIX Candle at 50 SMA")
Alert.append("WIX Candle Support")
Alert.append("WIX Candle Resistance")


#print(Alert)


def getCandle1Day(x):
    try:
        # print(x.name,len(df))
        # print(x)
        dt=x.data_dt
        o = x.open
        h = x.high
        l = x.low
        c = x.close
        print(dt,o,h,l,c)
        ln = round(h - l, 2)
        p_m = (ln/o) * 100 # percent move
        if p_m <0:
            p_m = p_m * -1
        # check if the doji is formed
        pre_ = ""
        d = c-o

        if d < 0:
            d = d * -1
        p = (d / o) * 100

        if p <= .10:
            pre_ = "Doji"

        wx_u = wx_d = 0
        if c > o:
            wx_u = round((h - c), 2)
            wx_d = round((o - l), 2)
        if c < o:
            wx_u = round((h - o), 2)
            wx_d = round((c - l), 2)

        wx_d_p = (wx_d / ln) * 100
        wx_d_p = round(wx_d_p, 2)
        wx_u_p = (wx_u / ln) * 100
        wx_u_p = round(wx_u_p, 2)

        wx_remk = pre_
        if p_m>=6:
            if wx_u_p > 40:
                wx_remk += " Upper Wix"
            if wx_d_p > 40:
                wx_remk += " Lower Wix"
        if p_m <6 and p_m>=3:
            if wx_u_p > 60:
                wx_remk += " Upper Wix"
            if wx_d_p > 60:
                wx_remk += " Lower Wix"

        #if p_m >=6 and p_m/p>=2: #if movement is more then 5% and half of the gain are lost then this is shadow candle
        #    wx_remk += " Gain Lost"

        print(dt,d,p_m,p,wx_d_p, wx_u_p)
        #print(dt, p_m,p)
        return wx_remk.strip()

    except Exception as e:
        print("Error in Get Candle", str(e))
        return "Error in Candle"
    # print(o,h,l,c,ln,wx_u,wx_d,wx_d_p,wx_u_p)

    # return f"ln={ln} wx_down {wx_d} wx_up {wx_u} "
    # print(wx_remk)


def doTA(df):


    def getCandle(x):
        try:
            #print(x.name,len(df))
            #print(x)
            o = x.open
            h = x.high
            l = x.low
            c = x.close
            ln = round(h-l,2)

            #check if the doji is formed
            pre_=""
            d=o-c
            if d<-1:
                d=d*-1
            p = (d/o) * 100
            if p<.5:
                pre_="Doji"

            wx_u = wx_d = 0
            if c>o:
                wx_u = round((h-c),2)
                wx_d = round((o-l),2)
            if c<o:
                wx_u = round((h-o),2)
                wx_d = round((c-l),2)

            wx_d_p = (wx_d / ln ) * 100
            wx_d_p = round(wx_d_p, 2)
            wx_u_p = (wx_u / ln) * 100
            wx_u_p = round(wx_u_p, 2)

            wx_remk=pre_
            if wx_u_p>55:
                wx_remk +=  " Upper Wix"
            if wx_d_p>55:
                wx_remk +=  " Lower Wix"


            if x.name == len(df) -1: #latest data day


                df1=dfp[dfp['Stock']==x.sym].copy()

                if len(df1) == 0:
                    print("Support Resistance Data Not Available for ",x.sym)
                else:
                    col=['WS','WR']
                    #print(df1[col])
                    ws = wr = 0
                    for index, row in df1.iterrows():
                        ws = row.WS
                        wr = row.WR
                        ds = row.DS
                        dr = row.DR
                        hs = row.HS
                        hr = row.HR

                        #print(row.WS)
                    #print(df1.columns)
                    #print(df1.loc[1])
                    #print(df1.at[1,'WS'])
                    #ws=df1.loc[1].WS
                    #wr=df1.loc[1].WR
                    print(h,l,ds)
                    if h>ds and l<ds:
                        wx_remk += " Daily Support Line Touched"
                    if h > dr and l < dr:
                        wx_remk += " Daily Resistance Line Touched"
                    print(wx_remk)
                    #print("Support Resistance Data",ws,wr)
                    #pass



            return wx_remk
        except Exception as e:
            print("Error in Get Candle",str(e))
            return "Error in Candle"
        #print(o,h,l,c,ln,wx_u,wx_d,wx_d_p,wx_u_p)

        #return f"ln={ln} wx_down {wx_d} wx_up {wx_u} "
        #print(wx_remk)

    def BuySell(x):
        s = x.sma_status
        dt=x.data_dt
        o = x.open
        c = x.close
        l = x.low
        s50 = x.sma50
        s20 = x.sma20
        cdl=x.Candle
        bs_remk = ""
        if s == "Bull" and (o<s50 and c>s20):
            bs_remk += " Super Candle Cross 20 and 50"
        else:
            if s == "Bull" and (o < s50 and c > s50):
                # print(s,o,c,s50)
                bs_remk += " Buy-50 SMA Cross"
            if s == "Bull" and (o < s20 and c > s20):
                # print(s,o,c,s50)
                bs_remk +=  " Buy-20 SMA Cross"
            if "Lower Wix" in cdl:
                d = l-s20
                p = (d/s20) * 100
                #print(dt,cdl,p)
                if p<1.25:
                    bs_remk +=  " 20 SMA Candle Support"
        return bs_remk
    def SMAStatus(x):
        csma20 = x.sma20
        csma50 = x.sma50
        d = x.data_dt
        #print("SMA ",d,csma20,csma50)
        if csma20 > csma50:
            return "Bull"
        else:
            return "Bear"

    def SMACross(x):
        # y=x.shift(2)
        # print(y.data_dt)
        # print(x.data_dt)
        # print(x.name)
        if x.name > 0:
            psma20 = df.at[x.name - 1, "sma20"]
            psma50 = df.at[x.name - 1, "sma50"]
            csma20 = x.sma20
            csma50 = x.sma50

            # print(p_dt, x.data_dt)

            if psma20 < psma50 and csma20 > csma50:
                return "Bullish Cross Over"
            if psma20 > psma50 and csma20 < csma50:
                return "Bearish Cross Over"


    df['p_close'] = df['close'].shift(1)
    df['cdl1Day'] = df.apply(getCandle1Day, axis=1)
    df['Candle'] = df.apply(getCandle, axis=1)
    df['Candle'] = df.apply(getCandle, axis=1)
    df['sma_remark']=df.apply(SMACross,axis=1)
    df['sma_status']=df.apply(SMAStatus,axis=1)
    df['Trade']=df.apply(BuySell,axis=1)
"""
sym='RELIANCE'
sdt = '2021-01-01'
edt = '2021-10-29'
print("Analysis Start for ", sym)
sqcon = pConf.GetSQALCCon('Local')
sql = f"select * from tblyahoo where sym='{sym}' and typ='CashDay' and dt >= '{sdt}' and dt<='{edt}'"
print(sql)


df = pd.read_sql(sql, sqcon)
if len(df) ==0:
    print("no data found for ", sym)
    exit(1)
df.rename(columns={'opn':'open','cls':'close','dt':'data_dt'},inplace=True)
doTA(df)
df.to_csv('test.csv')
#df['ODC'] = df.apply(calcOneDayCandle, axis=1)
print(df)
"""

sqcon = pConf.GetSQALCCon('Local')
dt='2021-10-29'
sym='BAJAJFINSV'
sdt = '2021-08-01'
edt = '2021-10-29'
#sql = f"select sym,opn,high,low,cls,dt from tblyahoo where dt='{dt}' and typ='CashDay' and sym in (select nsecode from tblstockmaster master where nse50='Y')"
sql = f"select sym,opn,high,low,cls,dt from tblyahoo where sym='{sym}' and typ='CashDay' and dt >= '{sdt}' and dt<='{edt}' order by dt desc"
#print(sql)
#exit(1)
df = pd.read_sql(sql, sqcon)
if len(df) ==0:
    print("no data found for ")
    exit(1)
df.rename(columns={'opn':'open','cls':'close','dt':'data_dt'},inplace=True)
df['cdl1Day'] = df.apply(getCandle1Day, axis=1)
df.to_csv('data.csv')

