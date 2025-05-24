import pandas as pd
import pystock_conf as pc

def print_debug(debug, message):
    if debug:
        print(f"Debug: {message}")

def setBasic(grp,dt):
    debug=True
    print_debug(debug, f"Starting setBasic with dt={dt} ")

    # pc.exeSQL("delete from tbltrd50;")
    sql = f"select * from stockdata.tbltrd50 where tdt='{dt}'"
    res, df = pc.getDF(sql)

    print_debug(debug, f"Retrieved {len(df)} records from tbltrd50 for date {dt}")

    if len(df) == 10:
        print("all 10 records exist for day ", dt)
    else:
        sql = f"select ncode, icode from stockdata.tblstockmaster where ncode in (select ncode from tblgroup where grp='{grp}')"
        res, df = pc.getDF(sql)

        print_debug(debug, f"Retrieved {len(df)} records from tblstockmaster for Nifty50 group")

        sql_to_insert = """
        insert into stockdata.tbltrd50(tdt, ncode, icode) values (%s, %s, %s)
        """

        data_to_insert = [(dt, row['ncode'], row['icode']) for index, row in df.iterrows()]

        print_debug(debug, f"Prepared {len(data_to_insert)} records to insert into tbltrd50")

        res, cnt = pc.insertMany(sql_to_insert, data_to_insert)
        if res:
            print(cnt, " rows inserted successfully")

    # update lot
    sql = f"select distinct sym, lot from tblfo where dt=(select max(dt) from tblfo);"
    res, df_lot = pc.getDF(sql)

    print_debug(debug, f"Retrieved {len(df)} records from tblfo for lot")

    for index, row in df.iterrows():
        lot = df_lot[df_lot['sym'] == row['ncode']]['lot'].values[0]
        sql = f"update tbltrd50 set lot={lot} where ncode='{row['ncode']}'"
        print_debug(debug, f"Executing SQL: {sql}")
        pc.exeSQL(sql)

    res, df = pc.getDF(f"select * from tbltrd50 where tdt='{dt}'")
    print_debug(debug, f"Retrieved {len(df)} records from tbltrd50 after update for date {dt}")
    print(df.head(5))
        
def UpdateQuotes(expdt,tdt):
    import time
    import srv_breeze as sb
    import pystock_conf as pc
    isec=sb.getBreezeKey('icRax')
    expdt="2024-10-31"
    dt="2024-10-17"
    
    sql=f"select * from tbltrd50 where tdt='{dt}'"
    res,df=pc.getDF(sql)
    l=len(df)
    
    for index,row in df.iterrows():
        n=row['ncode']
        i=row['icode']
        #ltp=row['ltp']
  
        q=isec.get_quotes(stock_code=i,exchange_code="NSE")
        NextStep=True
        
        if 'Success' in q:
            q=q['Success'][0]
            #print(q['stock_code'],q['previous_close'],q['ltp'],q['ltp_percent_change'])
            ltp=q['ltp']
            pchg=q['ltp_percent_change']
        else:
            NextStep=False
        
        if NextStep:
            u=ltp+(ltp*.10)
            l=ltp-(ltp*.10)
            u=ltp
            l=ltp
            cc1=isec.get_option_chain_quotes(stock_code=i,exchange_code="NFO",product_type="options",expiry_date=f"{expdt}T06:00:00.000Z",right="call")
            dfc1=pd.DataFrame(cc1['Success'])
            pc1=isec.get_option_chain_quotes(stock_code=i,exchange_code="NFO",product_type="options",expiry_date=f"{expdt}T06:00:00.000Z",right="put")
            dfp1=pd.DataFrame(pc1['Success'])
            #print(cc1)
            dfc1=dfc1[dfc1['strike_price']>u ]      
            d=dfc1[dfc1['ltp']>0 ].iloc[0]        
            cstk=d.strike_price
            cent=d.best_bid_price
            
            dfp1=dfp1[dfp1['strike_price']<l  ]
            d=dfp1[dfp1['ltp']>0 ].iloc[-1]
            pstk=d.strike_price
            pent=d.best_bid_price
    
            sql=f"update tbltrd50 set ltp={ltp},pchg={pchg},state='Steady', cstk={cstk},cent={cent}, pstk={pstk}, pent={pent} where ncode='{n}'"
            pc.exeSQL(sql) 
            time.sleep(.10)        
            print(i,ltp,pchg,cstk,cent,pstk,pent)
    return "Quotes Updated"

def updateBidOffer(expdt,tdt):
    import time
    import srv_breeze as sb
    import pystock_conf as pc
    isec=sb.getBreezeKey('icRax')
    expdt="2024-10-31"
    dt="2024-10-17"
    
    sql=f"select * from tbltrd50 where tdt='{dt}'"
    res,df=pc.getDF(sql)
    l=len(df)
    
    for index,row in df.iterrows():
        n=row['ncode']
        i=row['icode']
        #ltp=row['ltp']
  
        q=isec.get_quotes(stock_code=i,exchange_code="NSE")
        NextStep=True
        
        if 'Success' in q:
            q=q['Success'][0]
            #print(q['stock_code'],q['previous_close'],q['ltp'],q['ltp_percent_change'])
            ltp=q['ltp']
            pchg=q['ltp_percent_change']
        else:
            NextStep=False
        
        if NextStep:
            u=ltp+(ltp*.10)
            l=ltp-(ltp*.10)
            u=ltp
            l=ltp
            cc1=isec.get_option_chain_quotes(stock_code=i,exchange_code="NFO",product_type="options",expiry_date=f"{expdt}T06:00:00.000Z",right="call")
            dfc1=pd.DataFrame(cc1['Success'])
            pc1=isec.get_option_chain_quotes(stock_code=i,exchange_code="NFO",product_type="options",expiry_date=f"{expdt}T06:00:00.000Z",right="put")
            dfp1=pd.DataFrame(pc1['Success'])
            #print(cc1)
            dfc1=dfc1[dfc1['strike_price']>u ]      
            d=dfc1[dfc1['ltp']>0 ].iloc[0]        
            cstk=d.strike_price
            cent=d.best_bid_price
            
            dfp1=dfp1[dfp1['strike_price']<l  ]
            d=dfp1[dfp1['ltp']>0 ].iloc[-1]
            pstk=d.strike_price
            pent=d.best_bid_price
    
            sql=f"update tbltrd50 set ltp={ltp},pchg={pchg},state='Steady', cstk={cstk},cent={cent}, pstk={pstk}, pent={pent} where ncode='{n}'"
            pc.exeSQL(sql) 
            time.sleep(.10)        
            print(i,ltp,pchg,cstk,cent,pstk,pent)
    return "Quotes Updated"


def PlaceOrder():
    import time
    e1="2024-10-31"
    vd="2024-10-11"
    
    sql=f"select * from tbltrd50 where tdt='{dt}' and state='Steady' limit 1"
    res,df=pc.getDF(sql)
    l=len(df)
    
    for index,row in df.iterrows():
        n=row['ncode']
        i=row['icode']
        lot=row['lot']
        #ltp=row['ltp']
    
    
        q=isec.get_quotes(stock_code=i,exchange_code="NSE")
        NextStep=True
        
        if 'Success' in q:
            q=q['Success'][0]
            #print(q['stock_code'],q['previous_close'],q['ltp'],q['ltp_percent_change'])
            ltp=q['ltp']
            pchg=q['ltp_percent_change']
        else:
            NextStep=False
        u=ltp+(ltp*.10)
        l=ltp-(ltp*.10)
        
        if NextStep:
            
            cstk=row['cstk']
            pstk=row['pstk']
            cent=row['cent']
            pent=row['pent']
            print(i,cstk,e1,"call")
            try:
                pass
                qc=isec.get_quotes(stock_code=i,exchange_code="NFO",expiry_date=e1,product_type='options',right='call',strike_price=cstk)
                print(qc)
                qc=qc['Success'][0]   
                print(qc['best_bid_price'],qc['best_offer_price'])
                cent=qc['best_bid_price']
            except Exception as e:
                print(e)
            print(i,pstk,e1,"put")
            try:
                q=isec.get_quotes(stock_code=i,exchange_code="NFO",expiry_date=e1,product_type='options',right='put',strike_price=cstk)            
                q=q['Success'][0]   
                print(q['best_bid_price'],q['best_offer_price'])
                pent=q['best_bid_price']
                
            except Exception as e:
                print(e)
            print(q)
            
            q=sb.SellOption(isec,i,e1,"call",cstk,lot,"limit",cent,vd)
            print("Call Order Placed",q)
            q=sb.SellOption(isec,i,e1,"put",pstk,lot,"limit",pent,vd)
            print("Put Order Placed",q)
            
            sql=f"update tbltrd50 set ltp={ltp},pchg={pchg},state='OrderPlaced', cstk={cstk},cent={cent}, pstk={pstk}, pent={pent} where ncode='{n}'"
            pc.exeSQL(sql) 
            time.sleep(.10)        
            print(i,ltp,pchg,cstk,cent,pstk,pent)
                
    return l

def getOC(isec,sym,ex):
    q=isec.get_quotes(stock_code=sym,exchange_code="NSE",product_type="cash")
    #print(q)
    cash_p=q['Success'][0]['ltp']
    #print(cash_p)    
    dfc=getOptionChain(isec,sym,ex,"call")
    dfp=getOptionChain(isec,sym,ex,"put")
    return cash_p,dfc,dfp

def getOptionChain(isec,sym,ex,cp):
    oc=isec.get_option_chain_quotes(stock_code=sym,exchange_code="NFO",product_type="options",expiry_date=ex,right=cp)
    #oc=isec.get_option_chain_quotes(stock_code=sym,exchange_code="NFO",product_type="options",right=cp)
    df_oc=pd.DataFrame(oc['Success'])
    df_oc.columns
    cols=['stock_code', 'expiry_date', 'right','strike_price','ltp','open_interest',
             'ltt', 'best_bid_price', 'best_bid_quantity',
           'best_offer_price', 'best_offer_quantity', 'open', 'high', 'low']
    
    df_oc = df_oc[cols].copy()
    cols1=['stock', 'exp', 'cepe','stk', 'ltp','oi',
            'ltt', 'bid', 'bid_q',
           'offer', 'offer_q', 'open', 'high', 'low']
    df_oc.columns=cols1
    df_oc["exp"] = pd.to_datetime(df_oc["exp"]).dt.strftime("%d-%b")
    df_oc["ltt"] = pd.to_datetime(df_oc["ltt"]).dt.strftime("%d-%b %H:%M")
    df_oc["PL"] = df_oc["ltp"]-df_oc["open"]
    #df_oc.insert(loc=0,1,["cash"] =cash_p
    return df_oc    