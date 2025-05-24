def doTradeAction(args):
    params = args.get('rep')    
    #print("paramas",params)
    if params=="" or params==None:
        with open('trade.html', 'r') as file:
            content = file.read()
        return content
    rep=params.split(',')[0]
    if rep=="getTrades":
        tdt=args.get('dt')
        return getTrade(tdt)

    if rep=="updateQuotes":
        tdt=args.get('dt')
        return updateQuotes(tdt)
    if rep=="updateBidOffer":
        tdt=args.get('dt')
        return updateBidOffer(tdt)
        
    if rep=='getOpenPos':
        return getOpenPosition()
    if rep=="doSqureOff":
        trdinfo=args.get('trdinfo')
        return doSqureOff(trdinfo)        
    return "No Action"

def getTrade(tdt):
    print("enter getTrade",tdt)
    import pystock_conf as pc
    import livetrade as lt
    sql=f"select * from tbltrd50 where tdt='{tdt}'"
    df=pc.getDF(sql)
    if len(df)==0:
        lt.setBasic('top10',tdt)
    sql=f"select * from tbltrd50 where tdt='{tdt}'"
    res,df=pc.getDF(sql)
    return df.to_html(table_id='tbltrd', index=False, justify='center', classes='my-table', escape=False)

def updateQuotes(tdt):
    print("enter updateQuotes",tdt)
    import pystock_conf as pc
    import livetrade as lt
    lt.UpdateQuotes('2024-10-31',tdt)
    sql=f"select * from tbltrd50 where tdt='{tdt}'"
    res,df=pc.getDF(sql)
    return df.to_html(table_id='tbltrd', index=False, justify='center', classes='my-table', escape=False)

def updateBidOffer(tdt):
    print("enter updateBidOffer",tdt)
    import pystock_conf as pc
    import livetrade as lt
    lt.updateBidOffer('2024-10-31',tdt)
    sql=f"select * from tbltrd50 where tdt='{tdt}'"
    res,df=pc.getDF(sql)
    return df.to_html(table_id='tbltrd', index=False, justify='center', classes='my-table', escape=False)
        
def doSqureOff(trdinfo):
    import json
    import srv_breeze as sb
    isec= sb.getBreezeKey('icRax')
    trdinfo_json = json.loads(trdinfo)
    for trd in trdinfo_json:
        sb.squareOff(isec,trd['trdno'],trd['qty'],trd['price'])
    trdinfo_json = json.loads(trdinfo)
def getOpenPosition():
    print("enter getOpenPosition")
    import srv_breeze as sb
    import pandas as pd
    isec= sb.getBreezeKey('icRax')
    l,df=sb.getPFPos(isec)
    #tbl = sb.get_openpos_html()
    df['pl']=df['pl'].astype(float)
    df1=df.groupby('stock').agg({'pl':'sum'}).reset_index()
    df1.insert(0, 'sno', range(1, 1 + len(df1)))
    total_row = df1[['pl']].sum().to_frame().T
    total_row['stock'] = 'Total'
    total_row['sno'] = ''
    df1 = pd.concat([df1, total_row], ignore_index=True)
    tbl1 = df1.to_html(table_id='tblopsum', index=False, justify='center', classes='my-table', escape=False)
    df.reset_index(inplace=True)
    df.rename(columns={'index': 'sno'}, inplace=True)
    df['SQ Price'] = df.apply(lambda row: f'<input type="text" id="txt{row["sno"]}" value="{row["ltp"]}" size="5" />', axis=1)
    df['Action'] = df.apply(lambda row: f'<button onclick="squareOff({row["sno"]})">Square Off</button>', axis=1)
    ret=tbl1
    ret = ret+df.to_html(table_id='tblopdet', index=False, justify='center', classes='my-table', escape=False)
    return ret
def tradeSim():
    print("this is trade simulation")

if __name__ == '__main__':
    tbl=getOpenPosition()
    print(tbl)

    