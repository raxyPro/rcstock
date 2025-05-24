import srv_breeze as sb
import pandas as pd 
import numpy as np



def getNames(x):
    isec = sb.getBreezeKey("icRax")
    ic = isec.get_names(exchange_code='NSE', stock_code=x)
    print(ic)
def getICCODE_FROM_NSE():
    def geticKey(x):
        ic = isec.get_names(exchange_code='NSE', stock_code=x)
        if 'isec_stock_code' in ic:
            return ic['isec_stock_code']
        else:
            return "Error"

    downloads_path = "c:\\raxData\\nseFiles"
    lot_file1 = downloads_path + "\\lot.csv"

    df_lot = pd.read_csv(lot_file1)

    df_lot['ic_key'] = df_lot['symbol'].apply(geticKey)
    df_lot.drop([0, 1, 2], inplace=True)


def checkTimeDifference():
    #dfpf
    from datetime import datetime
    t1 = datetime.now()
    print('Start time:', datetime.strftime( t1, "%H:%M:%S"))


    #1
    p1 = isec.get_portfolio_positions()


    #2 p=sb.getCashQuotes(isec,"RELIND")
    #2 p['Success'][0]['stock_code']
    #2 p['Success'][0]['ltp']

    #3 data=sb.getHistData(isec,"TATELX")
    #3 data

    t2 = datetime.now()
    print('end time:', datetime.strftime( t2, "%H:%M:%S"))


    delta = t2 - t1

    # time difference in seconds
    print(f"Time difference is {delta.total_seconds()} seconds")

    # time difference in milliseconds
    ms = delta.total_seconds() * 1000
    print(f"Time difference is {ms} milliseconds")

    df=pd.DataFrame(p1['Success'])
    cols=['stock_code','pnl']
    df[cols].round(2)

def getHistData(isec):
    def rsi(close, periods=14):

        close_delta = close.diff()

        # Make two series: one for lower closes and one for higher closes
        up = close_delta.clip(lower=0)
        down = -1 * close_delta.clip(upper=0)

        ma_up = up.ewm(com=periods - 1, adjust=True, min_periods=periods).mean()
        ma_down = down.ewm(com=periods - 1, adjust=True, min_periods=periods).mean()

        rsi = ma_up / ma_down
        rsi = 100 - (100 / (1 + rsi))
        return rsi
    import pandas as pd
    data = isec.get_historical_data(interval="1day",
                                    from_date="2022-01-01T07:00:00.000Z", to_date="2022-09-28T07:00:00.000Z",
                                    stock_code="ASIPAI", exchange_code="NSE", product_type="cash")
    # expiry_date="2022-10-27T07:00:00.000Z")
    # print(df)
    df = pd.DataFrame(data["Success"])
    cols = df.columns
    print("data download", len(df))

    #change columns tyoe
    df = df[['stock_code', 'datetime', 'open', 'high', 'low', 'close','volume']]
    df.sort_values(by=['datetime'],ascending=[False])
    for column in df.columns:
        if column == 'datetime':
            pass
        elif column == 'stock_code':
            pass
        else:
            df[column] = df[column].astype(float)
    #add RSI
    df['RSI'] = rsi(df['close'])
    df.sort_values(by=['datetime'],ascending=[False]).head(20)
    df
def dataframe_options():
    pd.set_option('display.max_rows', None)
    pd.set_option('display.max_columns', None)
    pd.set_option('display.width', 1000)
    pd.set_option('display.colheader_justify', 'center')
    pd.set_option('display.precision', 3)

    
def CalculateLatency(isec):
    # r,l=sb.CalculateLatency(isec)

    import time
    start = time.time()
    call = isec.get_quotes(stock_code="NIFTY",
                                    exchange_code="NFO",
                                    product_type="options",
                                    expiry_date="2022-09-29T06:00:00.000Z",
                                    right="call",
                                    strike_price="18000")
    end = time.time()
    latency = end-start
    print(round(latency,2))
    return call,latency

    def op_method1():
        cols = ['segment', 'product_type', 'exchange_code', 'stock_code', 'expiry_date', 'strike_price', \
                'right', 'action', 'quantity', 'average_price', 'ltp']
        stpath = getStockPath()
        p2 = stpath + "op.txt"
        with open(p2, 'rb') as file:
            # A new file will be created
            d1 = pickle.load(file)
            # print(d1)
        # print(d1)
        dict_op = d1['Success']
        d1 = dict_op[0]
        h1 = "<html><body><table border=1><tr>"
        for d in d1:
            if d in cols:
                h1 = h1 + f"<td>{d}</td>"
        h1 = h1 + "</tr>"

        for d1 in dict_op:
            print(d1)
            h1 = h1 + "<tr>"
            for d in d1:
                if d in cols:
                    h1 = h1 + f"<td>{d1[d]}</td>"
            h1 = h1 + "</tr>"
        h1 = h1 + "</table></body></html>"
        # print(h1)

        file = open("t.html", "w")
        file.writelines(h1)
        file.close()



 
def load_trade_df_from_disk():

    import json, os
    stpath = getStockPath()
    path = stpath + "\\data\\trades\\"
    dir_list = os.listdir(path)
    jlist = []
    for file in dir_list:
        # print(fl)
        fl = open(path + file, "r")
        l = fl.readlines()
        j = json.loads(l[0])
        # print(j)
        jlist.append(j)
        fl.close()

    df = pd.DataFrame(jlist)

    cols = ['order_id', 'trade_date', 'product_type', 'exchange_code', 'stock_code', 'expiry_date', 'strike_price', \
            'right', 'action', 'quantity', 'average_cost', 'ltp', 'total_taxes', 'Key', 'Stage']
    cols1 = ['Order_ID', 'Date', 'Product', 'EXCH', 'Stock', 'Exp Dt', 'Strike', 'Opt', 'Act', 'Qty', 'Avg', 'ltp',
             'Cost', 'Key', 'Stage']

    df1 = df[cols].copy()
    df1.columns = cols1
    # return df1.columns

    convert_dict = {'Avg': float, 'ltp': float, 'Cost': float}
    df1 = df1.astype(convert_dict)
    df1 = df1.round(2)
    # pd.options.display.float_format = '{:.2f}'.format

    # df1['Cost'] = df1['Cost'].map('{:,.2f}'.format)

    # print(df1.sum())

    df1['Action'] = ""
    for index, row in df1.iterrows():
        oid = row["Order_ID"]
        ky=row["Key"]
        sg=row["Stage"]

        s = row["Exp Dt"]
        ky_part=datetime.strptime(s, "%d-%b-%Y").strftime("%d%b")

        if ky=="":
            ky=row["Stock"].title() +ky_part

        if sg=="":
            sg="Init"

        df1.loc[index, 'Key'] = f"""<input size="10" type="text" id="Key_{oid}" value="{ky}"></input>"""
        df1.loc[index, 'Stage'] = f"""<input size="10" type="text" id="Stage_{oid}" value="{sg}"></input>"""
        df1.loc[index, 'Action'] = f"""<input onclick="SaveTradeData('{oid}')" type="button" value="Save" name="Save_{oid}"></input>"""

    return df,df1





def get_tradebook_html_from_disk():
    df,df1 = load_trade_df_from_disk()
    #print(df1['Key1'])
    df2 = df1.sort_values(by='Order_ID',ascending=False)
    #(open("df2.html", "w")).writelines(df2.to_html())
    html = df2.to_html()
    html = html.replace("&lt;","<")
    html = html.replace("&gt;", ">")
    (open("df2.html", "w")).writelines(html)

    return html

def get_tradebook_html(isec_p,live_data):
    stpath = getStockPath()
    p2 = stpath + "tb.binary"

    if live_data:
        t = datetime.today()
        t=t.strftime("%Y-%m-%d")
        f=datetime.now() - timedelta(days=2)
        d_1 = isec_p.get_trade_list(from_date=f"{t}T06:00:00.000Z",
                                  to_date=f"{t}T06:00:00.000Z",
                                  exchange_code="NFO",
                                  product_type="",
                                  action="",
                                  stock_code="")
        print(d_1)
        file=open(p2,"wb")
        pickle.dump(d_1,file)

    file=open(p2,"rb")
    d1 = pickle.load(file)
    print(d1)

    dict_op = d1['Success']
    df = pd.DataFrame(dict_op)
    if len(df)==0 :
        html = "no trade found for today"
        return html
    df['Key'] = ""
    df['Stage'] = ""

    lst=[]
    for index, row in df.iterrows():
        oid = row["order_id"]
        f = stpath + "\\data\\trades\\" + "Trades" + oid + ".txt"
        if os.path.exists(f):
            lst.append("file exists" + f)
        else:
            file = open(f, "w")
            file.write(row.to_json())
            lst.append("file written" + f)
            file.close

        # df.loc[index, ['comment']]=oid

        # print(row.to_json())
        #
        # df.to_excel("tradebook.xlsx")
        # print(f"{oid} saved")
    html = ""
    for l in lst:
        html = html + l  + "<br>"

    return html

def updateTradesFromOP(isec):
    import sqlite3
    conn = sqlite3.connect('c:\\raxdata\\raxStock.db')
    df=getPFPos(isec)
    now = datetime.now()
    ltt=now.strftime("%d-%b-%Y %H:%M:%S")
    df=df.query("prd!='Cash'").copy()
    df = df.query("prd!='BTST'").copy()
    for index,row in df.iterrows():
            p = row.prd

            #e,e1,e2,t,st==""
            s = row.stock
            e = row.exp
            t = row.right
            l = row.ltp
            st=row.stk_pr
            #print(t=="Call")
            if t=="Call":
                t="CE"
            if t=="Put":
                t="PE"
            if p=="Futures":
                t="XX"
            #print(t)
            st = row.stk_pr
            if p=="Options" or p=="Futures":
                e1=datetime.strptime(e, '%d-%b-%Y')
                e2 = e1.strftime("%d-%b-%Y")
            p = row.ltp
            print(p,s,e,t,st,p)
            sql = f"update tblTradePos set ltp={l} , ltt='{ltt}' where Stock='{s}' and typ='{t}' and exp='{e2}' and Strike={st}"
            #print(sql)
            conn.execute(sql)
            conn.commit()
            #sql = f"select count(*) from tblTradePos where Stock='{s}'"
            #cur.execute(sql)
            #res = cur.fetchall()
            #print(type(res))
            #print(type(res[0][0]))

            
def updateOpenPosQuote(isec):

    import math
    print("price fetch started")
    import sqlite3
    conn = sqlite3.connect('c:\\raxdata\\raxStock.db')
    # fl=r"C:\Users\Hp\Dropbox\files2sort\Trading\Trades H2-2023.xlsm"
    # df_ic=pd.read_excel(fl)

    #sql="update tblTradePos set ltp=0, ltt='' where Stock='TATPOW'"
    #delete_ltp = False
    #if delete_ltp:
    #    sql = "update tblTradePos set ltp=0, ltt=''"
    #    conn.execute(sql)
    #    conn.commit()
    from datetime import datetime
    now = datetime.now()
    sql="SELECT * from tblTradePos where AC='JM' and Status!='Closed'"
    print(sql)
    df_ic = pd.read_sql_query(sql, conn)

    #df_ic = pd.read_sql_query("SELECT * from tblTradePos", conn)
    df_ic['pl1'] = 0
    for index, row in df_ic.iterrows():
        fetchTime=True
        s = row.Stock
        e = row.Exp
        t = row.Typ
        st = row.Strike
        p = row.Price
        qt = row.Qty
        sn = row.ID

        l = row.ltp
        lt = row.ltt
        if math.isnan(l):
            l = 0

        if lt != "" and lt is not None:
            lt_d=datetime.strptime(lt,"%d-%b-%Y %H:%M:%S")
            dlt = now - lt_d
            if dlt.days==0 and (lt_d.hour == 15 and lt_d.minute>=28):
                fetchTime=False
        # print(l)
        sts = row.Status
        if sts == "Closed":
            fetchTime = False

        e1 = datetime.strptime(e, '%d-%b-%Y')
        e2 = e1.strftime("%Y-%m-%d")
        # print(e2)
        if t == "CE":
            t = "call"
        if t == "PE":
            t = "put"
        if t == "XX":
            t = "others"
        i = row.Inst
        if i == "Option":
            i = "options"
        if i == "Future":
            i = "futures"
        # checkForLtp=True
        # if l==0 and s is not None and sts!="Closed":
        fetchTime=True
        if fetchTime:
            try:
                q = isec.get_quotes(stock_code=s,
                                    exchange_code="NFO",
                                    expiry_date=f"{e2}T06:00:00.000Z",
                                    product_type=i,
                                    right=t,
                                    strike_price=f"{st}")
            except Exception as e:
                q={}
                q['Status'] = '1000'
                q['Description'] = str(e)
            print("Quote Fetched", l, " for ", s, i, t, st, e2)
            if q['Status'] == 200:
                if q['Success'] is None:
                    print("not fetched", q)
                    l = 0
                    ltt = ''
                else:
                    l = q['Success'][0]['ltp']
                    ltt = q['Success'][0]['ltt']
                    # print(l,ltt)
                    df_ic.loc[index, "ltp"] = l
                    df_ic.loc[index, "ltt"] = ltt
                    sql = f"update tblTradePos set ltp={l} , ltt='{ltt}' where ID='{sn}'"
                    conn.execute(sql)
                    conn.commit()
                # print(type(l),type(p),type(qt))
            else:
                print("Error in API",q)
        if l != 0:
            pl1 = (l - p) * qt
            df_ic.loc[index, "pl1"] = pl1
    print("price fetched")
    return "price fetched Successfully"
    df_ic.to_csv("openpos.csv")
def getPl(isec):
    trdlist = []
    trade = {"sym:ASIPAI", "qty:600", "bs:Buy", "bp:5.19"}

    dix1 = 74.25
    ap1 = 62.35
    drr1 = 32.7
    tmot1 = 2.35
    tcs1 = 17.65

    p = isec.get_quotes(stock_code="DIXTEC", exchange_code="NFO", expiry_date="2022-06-30T06:00:00.000Z",
                          product_type="options",
                          right="call", strike_price="3500")
    dix2 = p['Success'][0]['ltp']
    p = isec.get_quotes(stock_code="ASIPAI", exchange_code="NFO", expiry_date="2022-06-30T06:00:00.000Z",
                          product_type="options",
                          right="call", strike_price="2650")
    ap2 = p['Success'][0]['ltp']

    p = isec.get_quotes(stock_code="DRREDD", exchange_code="NFO", expiry_date="2022-06-30T06:00:00.000Z",
                          product_type="options",
                          right="put", strike_price="4100")
    drr2 = p['Success'][0]['ltp']

    p = isec.get_quotes(stock_code="TATMOT", exchange_code="NFO", expiry_date="2022-06-30T06:00:00.000Z",
                          product_type="options",
                          right="put", strike_price="360")
    tmot2 = p['Success'][0]['ltp']

    p = isec.get_quotes(stock_code="TCS", exchange_code="NFO", expiry_date="2022-06-30T06:00:00.000Z",
                          product_type="options",
                          right="put", strike_price="3000")
    tcs2 = p['Success'][0]['ltp']

    d = ((dix2 - dix1) * 125)
    d = round(d, 2)
    a = ((ap2 - ap1) * 150)
    a = round(a, 2)
    dr = ((drr2 - drr1) * -125)
    dr = round(dr, 2)
    t = ((tmot2 - tmot1) * -1425)
    t = round(t, 2)
    tc = ((tcs2 - tcs1) * -150)
    tc = round(tc, 2)

    # print (f"DIXON Buy at {dix1} Now {dix2} pl {d}")
    # print (f"ASIPAI Buy at {ap1} Now {ap2} pl {a}")
    # print (f"DRREDD Sell at {drr1} Now {drr2} pl {dr}")
    # print (f"TATMOT Sell at {tmot1} Now {tmot2} pl {t}")
    # print (f"TCS Sell at {tcs1} Now {tcs2} pl {tc}")
    tp = d + a + dr + t + tc

    return tp
def test():
    import time
    i = 0
    while True:
        tp = getPl()
        i = i + 1
        print(i, "Total Profit", tp)
        if tp < 500:
            playsound(r'C:\Program Files\Corel\Corel VideoStudio 2020\Samples\Audio\Drumroll.wav')
        print("Waiting")
        time.sleep(10)
        print("Wait Over")
def getPlcur(isec):
    wip1 = 5.7

    p = isec.get_quotes(stock_code="WIPRO", exchange_code="NFO", expiry_date="2022-06-30T06:00:00.000Z",
                          product_type="options",
                          right="put", strike_price="420")
    # print(p)
    wip2 = p['Success'][0]['ltp']

    w = ((wip2 - wip1) * 800 * -1)
    w = round(w, 2)

    # print (f"WIPRO sell at {wip1} Now {wip2} pl {w}")
    tp = w

    return tp

def test1():
    i = 0
    while True:
        tp = getPlcur()
        i = i + 1
        print(i, "Total Profit", tp)
        if tp < 500:
            # playsound(r'C:\Program Files\Corel\Corel VideoStudio 2020\Samples\Audio\Drumroll.wav')
            pass
        print("Waiting")
        time.sleep(60)
        print("Wait Over")
               
if __name__=="__main__":
    #getNames("RELIANCE")
    isec=sb.getBreezeKey("icRax")
    cf,pdf=getOptionChain(isec,"NIFTY", "24-Apr-25")
    print(cf)
    # #getHistData(isec)

    # df1, l, m, s, s1 = sb.getTrend(isec, "TCS")
    # #print(df1)
    # #df1.sort_values(by=['volume'],ascending=[False]).head(10)
    # df1.sort_values(by=['datetime'],ascending=[False]).head(10)
    # df1