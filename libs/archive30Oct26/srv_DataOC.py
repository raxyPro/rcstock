def getOCLive(ncode):
    print("enter getOCLive")
    import srv_breeze as sb
    import pandas as pd
    print(ncode)
    ic=ncode.upper()
    live_data=True
    if live_data:
        isec = sb.getBreezeKey('icRax')
        #get option chain from breeze api        
        #exp_dt='31-Oct-2024'
        exp_dt='26-Dec-2024'
        lot=200
        d=isec.get_quotes(stock_code=ic,exchange_code='NSE')
        print(d)
        cash_price=float(d['Success'][0]['ltp'])
        print(cash_price)
        data=isec.get_option_chain_quotes(stock_code=f'{ic}', exchange_code='NFO', expiry_date=f'{exp_dt}', product_type='options', right='call')
        cdf=pd.DataFrame(data['Success'])
        data=isec.get_option_chain_quotes(stock_code=f'{ic}', exchange_code='NFO', expiry_date=f'{exp_dt}', product_type='options', right='put')
        pdf=pd.DataFrame(data['Success'])
    else:
        cdf=pd.read_csv(r'C:\Users\Hp\OneDrive\nseZips\cdf.csv')
        pdf=pd.read_csv(r'C:\Users\Hp\OneDrive\nseZips\pdf.csv')
    
    #l=['exchange_code', 'product_type', 'stock_code', 'expiry_date', 'right','strike_price', 'ltp', 'ltt', 'best_bid_price', 'best_bid_quantity','best_offer_price', 'best_offer_quantity', 'open', 'high', 'low','previous_close', 'ltp_percent_change', 'upper_circuit','lower_circuit', 'total_quantity_traded', 'spot_price', 'ltq','open_interest', 'chnge_oi', 'total_buy_qty', 'total_sell_qty']
    cols=['exg','prd','stock','expiry','opt','strike','ltp','ltt','bbp','bbq','bop','boq','opn','hgh','low','pcls','pchg',      'uc','lc','tqt','spot','ltq','oi','chg_oi','t_buy','t_sel']
    cdf.columns=cols
    #cond='bbp>0 and bop>0 and opn>0 and strike>25000'
    #cdf=cdf.query(cond)
    pdf.columns=cols
    #pdf=cdf.query(cond)
    col_drop=['prd','exg','uc','lc','t_buy','t_sel','tqt','ltq']
    cdf.drop(col_drop,axis=1,inplace=True)
    pdf.drop(col_drop,axis=1,inplace=True)
    cdf['Prem']=cdf['ltp'] * 25
    html_table_call  = cdf.to_html(index=False, justify='center', classes='my-table')
    html_table_put  = pdf.to_html(index=False, justify='center', classes='my-table')
    return html_table_call,html_table_put

def ocDictBreeze(ncode,exp_dt):
    # from api to database the option chain data dictionary
    from datetime import datetime
    import srv_breeze as sb
    src = "ic_breeze"
    key1=f'LiveOptionChain {exp_dt}'
    dt = datetime.now()
    tm = datetime.now()
    print(dt,tm)    
    ic = ncode.upper()
    isec = sb.getBreezeKey('icRax')
    data_call=isec.get_option_chain_quotes(stock_code=f'{ic}', exchange_code='NFO', expiry_date=f'{exp_dt}', product_type='options', right='call')
    data_put=isec.get_option_chain_quotes(stock_code=f'{ic}', exchange_code='NFO', expiry_date=f'{exp_dt}', product_type='options', right='put')

    sql_insert_query = """
    INSERT INTO tbl_row_data (src, dt,tm,sym,key1,data,ic_code) VALUES (%s, %s, %s,%s,%s, %s,%s)
    """

    import pystock_conf as pc
    mydb = pc.getMSCon()
    con = mydb.cursor()
    con.execute("DELETE FROM tbl_row_data WHERE src=%s and sym=%s and key1=%s",(src,ncode,key1))
    mydb.commit()
    oc_data={}
    oc_data['call']=data_call
    oc_data['put']=data_put
    
    t=(src,dt,tm,ncode,key1,str(oc_data),ic)
    #print(t)
    con.execute(sql_insert_query, t)
    mydb.commit()
    
    print(f"{con.rowcount} rows inserted successfully for ",ncode,key1,ic,exp_dt )    
    #print(oc_data)
    con.close()
    mydb.close()


def ocDictBreeze_nifty50():
    print("enter ocDictBreeze_nifty50")
    import srv_DataOC as oc
    import pandas as pd
    import pystock_conf as pc
    mydb = pc.getMSCon()
    con = mydb.cursor()
    def getS():
        con.execute("select icode from tblstockmaster where ncode in(select ncode from tblgroup where grp='Nifty50');")
        rows = con.fetchall()
        for row in rows:
            ic_code=row[0]
            oc.ocDictBreeze(ic_code,'31-Oct-24')
    def getIndex():
        con.execute("select  distinct expdt from tblfo where sym='Nifty' and dt=(select max(dt) from tblfo);") 
        rows = con.fetchall()
        for row in rows:
            exp_dt=row[0]
            ic_code='NIFTY'
            oc.ocDictBreeze(ic_code,exp_dt)
    #con.execute("update tbl_row_data set key1='LiveOptionChain 2024-10-31' where sym!='NIFTY'") 
    #mydb.commit()
    getS()
    #getIndex()
    con.close()
    mydb.close()    
    

    
if __name__ == "__main__":
    #ocDictBreeze_nifty50()
    #importNseOptionFile()
    #doCalc('2024-10-10')
    getOCLive('NIFTY')
