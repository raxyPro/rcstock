import srv_breezev2 as sb
def get_exp_date():
    # This function retrieves the available expiry dates from the database or any other source
    exp_dates = ["2025-08-14", "2025-08-21", "2025-08-28"]  # Example static data
    return exp_dates

def getOrders():

    from_date = "2025-08-13"
    to_date = "2025-08-13"


    res,df=sb.getOrders(from_date, to_date)
    
    return df

def getOpenPosition(sb,isec):
    df=sb.getOpenPos(isec)
    df
    df.to_csv(r'c:\raxdata\openpos.csv')

    import pandas as pd
    df=pd.read_csv(r'c:\raxdata\openpos.csv')
    df.describe
    df.index
    df.columns
    col1={}
    col1['segment']='seg'
    col1['exchange_code']='exg'
    col1['Unnamed: 0']='col1'
    col1['product_type']='prod'
    col1['stock_code']='iccode'
    col1['expiry_date']='exp_dt'
    col1['strike_price']='stk'
    col1['right']='CE'
    col1['action']='act'
    col1['quantity']='qty'
    col1['average_price']='avg'

    df.rename(columns=col1,inplace=True)
    #df.drop(['col1','settlement_id'],axis=1,inplace=True)
    df['pl']=0
    cols=['seg','iccode','exp_dt','stk','qty','avg','CE','act','ltp','pl']
    df[cols].head(5)
    df.columns
    df.dtypes
    df=df[cols].copy()

    pl=0
    pl1=[]
    q=0
    qty1=[]
    for index, row in df.iterrows():
        q=row['qty']
        if row["act"]=="Sell":
            q=row['qty'] * -1
        qty1.append(q)
        pl = (row["ltp"] - row["avg"]) * q
        pl1.append(pl)
    df['qty']=qty1
    df['pl']=pl1
    df[cols]
    df['seq']=df.groupby('iccode').cumcount()
    #df.loc[:'iccode','pl']
    #df.groupby(by=["iccode"])['pl'].sum()
    #df[['iccode', 'pl']]
    df.index=[x for x in range(0,len(df))]
    df1=df.groupby('iccode').first().copy()
    l=[x for x in df1.index]
    df.to_excel(r'c:\raxdata\test.xlsx')
    return df
def UpdateTradeBook():
    #this procedure reads CSV file in download folder and update into the database all the trade value
    pass
if __name__=="__main__":
    pass