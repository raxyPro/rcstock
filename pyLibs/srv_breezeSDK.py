import pandas as pd
def callBreezeSDKAPI(isec,code):

    #get Historical Quotes Equity
    #1minute-5minute 30minute 1day
    if code=="placeOrderEquity":
        d=isec.place_order(stock_code="ITC",
                           exchange_code="NSE",
                           product="cash",
                           action="buy",
                           order_type="limit",
                           stoploss="",
                           quantity="10",
                           price="360",
                           validity="day"
                           )
        #print(d)

        if 'Success'  in d:
            d1=d['Success']
            o_ref = d1['order_id']
            print("Order is Placed Successfully and the order no is ",o_ref)
            d2=isec.get_order_list(exchange_code="NSE",
                          from_date="2023-03-10T10:00:00.000Z",
                          to_date="2023-03-19T10:00:00.000Z")
            df=pd.DataFrame(d2['Success'])
            print(df)

    if code == "getOrdderDetail":
        df=isec.get_order_detail(exchange_code="NSE",order_id=o_ref)
        return df


    if code == "OrderEquityCancel":
        isec.modify_order(order_id="202208191100000001",
                        exchange_code="NFO",
                        order_type="limit",
                        stoploss="0",
                        quantity="250",
                        price="290100",
                        validity="day",
                        disclosed_quantity="0",
                        validity_date="2022-08-22T06:00:00.000Z")


    if code=="histData1": #Cash
        tb=isec.get_historical_data_v2(interval="1day",
                                    from_date= "2022-09-01T07:00:00.000Z",
                                    to_date= "2023-03-19T07:00:00.000Z",
                                    stock_code="RELIND",
                                    exchange_code="NSE",
                                    product_type="cash")
        df=pd.DataFrame(tb['Success'])
        df['datetime']= pd.to_datetime(df['datetime'])
        df=df.sort_values(by=['datetime'])
        return df

    if code=="histData2": #Future
        #in case of minutes data the datetime field will have
        tb=isec.get_historical_data_v2(interval="1day",
                                      from_date="2022-06-01T07:00:00.000Z",
                                      to_date="2023-03-19T07:00:00.000Z",
                                      stock_code="RELIND",
                                      exchange_code="NFO",
                                      product_type="futures",
                                      expiry_date="2023-03-29T07:00:00.000Z",
                                      right="others",
                                      strike_price="0")
        df = pd.DataFrame(tb['Success'])
        df['datetime'] = pd.to_datetime(df['datetime'])
        df = df.sort_values(by=['datetime'])
        return df
    if code=="histData3": #Option
        #in case of minutes data the datetime field will have
        tb=isec.get_historical_data_v2(interval="1minute",
                                      from_date="2023-03-01T07:00:00.000Z",
                                      to_date="2023-03-19T07:00:00.000Z",
                                      stock_code="RELIND",
                                      exchange_code="NFO",
                                      product_type="options",
                                      expiry_date="2023-03-29T07:00:00.000Z",
                                      right="call",
                                      strike_price="2000")
        df = pd.DataFrame(tb['Success'])
        df['datetime'] = pd.to_datetime(df['datetime'])
        df = df.sort_values(by=['datetime'])
        return df

    if code=="TradeBook": #Option
        #in case of minutes data the datetime field will have
        # get Trade list
        f = "2023-01-01T06:00:00.000Z"
        t = "2023-03-10T06:00:00.000Z"
        e="NSE" #NSE or #NFO
        #if e="NSE" then it will return cash trade list other FO
        tb = isec.get_trade_list(from_date=f, to_date=t, exchange_code=e, product_type="", action="", stock_code="")
        df = pd.DataFrame(tb['Success'])
        df['trade_date'] = pd.to_datetime(df['trade_date'])
        df.sort_values(by=['trade_date'])
        return df

def noexec():
    d = isec.get_order_list(exchange_code="NSE",
                            from_date="2023-03-17T10:00:00.000Z",
                            to_date="2023-03-19T10:00:00.000Z")
    df = pd.DataFrame(d['Success'])
    df
