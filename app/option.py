def getOptionReport(args):
    
    
    params = args.get('rep')  
    rep=params.split(',')[0]
    print(rep)
    if rep=="getExpDates":
        return getExpDates()
    if rep=="getBhavDates":
        expdt = params.split(',')[1]
        #expdt='2024-10-31'
        return getBhavDates(expdt)
    if rep=='getFOStocks':
        return getFOStocks()
    if rep=='MLS':
        expdt = params.split(',')[1]
        bhavdt = params.split(',')[2]
        return getMLSReport(expdt,bhavdt)
    if rep=='AOP':
        expdt = params.split(',')[1]
        bhavdt = params.split(',')[2]
        num=params.split(',')[3]
        return getAOPReport(expdt,bhavdt,'top10','',num,True)
    if rep=='SABO':
        print("enter SABO")
        expdt = params.split(',')[1]
        dt = params.split(',')[2]
        ncode=params.split(',')[3]
        ret= get_SABO_Deals(expdt,dt,ncode)    
        print("Done SABO")
        return ret
    if rep=='OC':
        
        expdt = params.split(',')[1]
        bhavdt = params.split(',')[2]
        ncode=params.split(',')[3]
        print(ncode,expdt,bhavdt)
        return getOptionChain(ncode,expdt,bhavdt)
    
def get_SABO_Deals(expdt,dt,ncode): 
    from datetime   import datetime
    print("get_SABO_Deals",datetime.now())
    import pystock_conf as pc
    import pandas as pd
    import clsTrades as cts

    import importlib
    importlib.reload(cts)
    obj = cts.clsTradeSABO()

    print(expdt,dt,ncode)
    if ncode=='All':
        l = pc.getDF("select ncode from tblgroup where grp='Nifty50' ")[1]['ncode'].tolist()
        #l=['DIXON','HDFCBANK','HDFC','INFY','TCS']
        
        
        ltrd=[]
        for ncode in l:
            
            try:
                ret=obj.gen_trades(expdt,dt,ncode)
                if ret==True:
                    ltrd.append(obj.getBestTrade())
            except Exception as e:
                print("error here",e)
        
        

        dft = pd.concat(ltrd)
    else:
        ret=obj.gen_trades(expdt,dt,ncode)
        #print(ret)
        
        if ret==False:
            return obj.errMsg
        
        cdf = obj.cdf
        pdf = obj.pdf
        #dft = obj.getBestTrade()
        dft = obj.dft

    tbl_trd=dft.to_html(index=False, justify='center', classes='my-table')
    #------------
    #tbl_fo=pd.concat([cdf,pdf]).to_html(index=False, justify='center', classes='my-table')
    ret = "<div>  SABO Deals for " 
    ret = ret + ncode + " Expiry " + expdt + " on " + dt + "<br>"
    
    ret = ret + tbl_trd + "<br>"
    #ret = ret + tbl_fo 
    ret = ret + "</div>"

    
    return ret

def getExpDates():
    print("getExpDates")
    import pystock_conf as pc
    sql="select distinct expdt from tblfodates order by expdt desc;"    
    res,df = pc.getDF(sql)    
    df['expdt'] = df['expdt'].apply(lambda x: x.strftime('%Y-%m-%d'))
    #print(df.to_json(orient='records'))
    return df.to_json(orient='records')

def getBhavDates(expdt):
    print(expdt)
    import pystock_conf as pc
    #sql=f"select distinct dt from tblfodates where expdt='{expdt}' and year(dt)=year(expdt) and month(dt)=month(expdt) order by dt desc ;"    
    sql=f"select distinct dt from tblfodates where expdt='{expdt}'  order by dt desc limit 30;"    
    
    res,df = pc.getDF(sql)    
    #return f"data frame{len(df)}"
    df['dt'] = df['dt'].apply(lambda x: x.strftime('%Y-%m-%d'))
    #print(df.to_json(orient='records'))
    return df.to_json(orient='records')

def getAOPReport(expdt,bhavdt,grp,ncode1,num,tblGen):
    import pandas as pd
    import pystock_conf as pc
    from datetime   import datetime 
    num=int(num)
    
    #sql=f"select ncode as sym,dt,opn,cls,cls-opn as pl from tblbhav where dt='{bhavdt}' and ncode in (select ncode from tblgroup where grp='Nifty50') order by ncode;";
    sql=f"select ncode as sym,round(((cls-opn)/opn)*100,2) as pl from tblbhav where dt='{bhavdt}' and ncode in (select ncode from tblgroup where grp='{grp}') order by ncode;";
    res,dfq=pc.getDF(sql)

    stock_condition=''
    if ncode1 != '':
        stock_condition=f" AND f.sym = '{ncode1}'"

    sql=f"""
    SELECT  f.sym, f.cash, f.stk, f.opt, f.opn, f.cls,oprem,cprem,f.pl,f.lot
    FROM tblfo f
    LEFT JOIN tblgroup g ON f.sym = g.ncode
    LEFT JOIN tblbhav b ON f.sym = b.ncode  and b.intv='d' and  b.dt='{bhavdt}'
    WHERE g.grp = '{grp}' {stock_condition}
    AND f.expdt = '{expdt}'
    AND f.dt = '{bhavdt}'
    AND f.stk > b.opn
    AND f.opn > 0
    AND f.opt = 'CE'
    ORDER BY f.sym, f.stk;
    """
    print(sql)
    res,df=pc.getDF(sql)
    
    if num==1:
        dfc=df.groupby("sym").first()
    else:
        dfc=df.groupby("sym").nth(num-1)
    #print(dfc.head())
    #exit(1)
    #tbl=df.to_html(index=False, justify='center', classes='my-table')
    #tbl= tbl + "<br>"
    
    #tbl= tbl + f"Total {df['pl'].sum()}"  

    sql=f"""
    SELECT  f.sym, f.cash, f.stk, f.opt, f.opn, f.cls,oprem,cprem,f.pl,f.lot,{num},b.opn as c_opn, b.cls as c_cls
    FROM tblfo f
    LEFT JOIN tblgroup g ON f.sym = g.ncode
    LEFT JOIN tblbhav b ON f.sym = b.ncode  and b.intv='d' and  b.dt='{bhavdt}'
    WHERE g.grp = '{grp}' {stock_condition}
    AND f.expdt = '{expdt}'
    AND f.dt = '{bhavdt}'
    AND f.stk < b.opn
    AND f.opn > 0
    AND f.opt = 'PE'
    ORDER BY f.sym, f.stk desc;
    """
    #print(sql)
    res,df = pc.getDF(sql)    
    if num==1:
        dfp=df.groupby("sym").first()
    else:
        dfp=df.groupby("sym").nth(num-1)
    #print(dfp.head())
    dfa = pd.merge(dfc, dfp, on='sym', suffixes=('_ce', '_pe'))
    
    #print(dfa.head())
    dfa['total_pl'] = dfa['pl_ce'] + dfa['pl_pe']        
    
    #df.columns = map(str.lower, df.columns)

    total_pl_ce = dfa['pl_ce'].sum()
    total_pl_pe = dfa['pl_pe'].sum()
    total_pl = dfa['total_pl'].sum()
    dfa = pd.merge(dfa, dfq, on='sym',suffixes=('', 'cash'))
    summary_row = pd.DataFrame([['Total', total_pl, '','','','','','', '',total_pl_ce,'','','','','','','','',total_pl_pe,'', '',  '','',  '',]], columns=dfa.columns)
    dfa = pd.concat([summary_row, dfa], ignore_index=True)
    # Make the summary row bold
    dfa.iloc[0] = dfa.iloc[0].apply(lambda x: f'<strong>{x}</strong>')
    repname = "getAOPReport"
    gendt = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    key1=str(num)
    if ncode1 != '':
        key1=ncode1 + "-" + str(num)
    print(key1)
    #exit(1)
    sql = f"""
    INSERT INTO tbl_rep_data (repname, grp, expdt, dt,key1, pl_ce,pl_pe,pl_tot, gendt)
    VALUES ('{repname}', '{grp}', '{expdt}', '{bhavdt}', '{key1}','{total_pl_ce}','{total_pl_pe}','{total_pl}', '{gendt}')
    ON DUPLICATE KEY UPDATE
    pl_ce = VALUES(pl_ce),
    pl_pe = VALUES(pl_pe),
    pl_tot = VALUES(pl_tot);
    """
    #print(sql)
    
    pc.exeSQL(sql)

    if tblGen==True:
        tbl=dfa.to_html(index=False, justify='center', classes='my-table', escape=False)
    else:
        tbl="Just Done"

    return tbl
    
def getFOStocks():
    import pystock_conf as pc
    sql = f"SELECT ncode FROM tblstockmaster WHERE ncode in(select ncode from tblgroup where grp='NiftyFo') order by ncode;"
    print(sql)
    res,df = pc.getDF(sql)
    print("after getDF")
    if res:
        #print(df.to_json(orient='records'))
        pass
    return df.to_json(orient='records')

def getMLSReport(expdt,bhavdt):
    #most liquid option for the day 
    import pandas as pd
    import pystock_conf as pc
    sql=f"select sym,sum(tval)  from tblfo where expdt='{expdt}' and dt='{bhavdt}' group by sym order by sum(tval) desc limit 30"
    print(sql)
    res,df = pc.getDF(sql)
    df.columns=['Symbol','Total Value']
    df.insert(0, 'SNO', range(1, 1 + len(df)))
    #df.reset_index(drop=True, inplace=True)
    df['Total Value'] = df['Total Value'].apply(lambda x: '{:,.0f}'.format(x))
    print(df)
    #df.to_csv(r"C:\Users\Hp\OneDrive\nseZips\optionReport\mlc.csv")
    #print("report generated mlc.csv")
    #df = pd.read_csv(r"C:\Users\Hp\OneDrive\nseZips\optionReport\mlc.csv")
    return df.to_html(index=False, justify='center', classes='my-table')    

def getOptionChain(ncode,expdt,bhavdt):
    import pystock_conf as pc
    import datetime
    res,dfs=pc.getDF(f"select * from tblstockmaster where ncode='{ncode}'")
#    print(df.to_html)
    oc_data={}
    oc_data['stock_info']=dfs.to_html(index=False, justify='center', classes='my-table')

    res,dfs=pc.getDF(f"select * from tblbhav where ncode='{ncode}' and intv='d' and dt='{bhavdt}'")
#    print(df.to_html)
    
    oc_data['stock_bhav']=dfs.to_html(index=False, justify='center', classes='my-table')

    f_cols="sym,lot,cash,opt,opn,cls,oi,chg_oi,stk"
    c_cols="sym,lot,cash,opt,opn,cls,oi,chg_oi,stk"
    p_cols="opt,opn,cls,oi,chg_oi,stk"
    sql=f"select {f_cols} from tblfo where sym='{ncode}' and expdt='{expdt}' and dt='{bhavdt}' and opt='XX'"
    print(sql)
    res,dff=pc.getDF(sql)
    oc_data['Fut_data']=dff.to_html(index=False, justify='center', classes='my-table')

    sql=f"select {c_cols} from tblfo where sym='{ncode}' and expdt='{expdt}' and dt='{bhavdt}' and opt='CE' order by stk"
    print(sql)
    res,dfc=pc.getDF(sql)
    oc_data['Call_data']=dfc.to_html(index=False, justify='center', classes='my-table')

    sql=f"select {p_cols} from tblfo where sym='{ncode}' and expdt='{expdt}' and dt='{bhavdt}' and opt='PE' order by stk"
    print(sql)
    res,dfp=pc.getDF(sql)
    oc_data['Put_data']=dfp.to_html(index=False, justify='center', classes='my-table')
    import pandas as pd
    dfoc = pd.merge(dfc, dfp, on='stk', suffixes=('_ce', '_pe'))
    oc_data['Merged_data'] = dfoc.to_html(index=False, justify='center', classes='my-table')

    ttl = "Option Chain for  " + ncode + " expiry " + expdt + " bhavdt " + bhavdt +" Generated on " +   datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    tbl = ttl+ "<br>"+ oc_data['stock_info']+oc_data['stock_bhav']+oc_data['Fut_data'] + oc_data['Merged_data']
    return tbl
def runAOPBatch():
    import pystock_conf as pc
    grp="top10"
    sql=f"select ncode from tblgroup where grp='{grp}'"
    res,df = pc.getDF(sql)
    slist=df['ncode'].tolist()
    
    for sym in slist:
        expdt='2024-10-31'
        print(f"generating report for {sym} {expdt}")
        sql = f"select distinct expdt,dt from tblfo where expdt='{expdt}' and month(dt)=month(expdt) and year(dt)=year(expdt) order by dt"
        res,df = pc.getDF(sql)
        #print(df)
        #exit(1
        for index, row in df.iterrows():
            print(row['expdt'],row['dt'])
            getAOPReport(row['expdt'],row['dt'],grp,sym,1,False)
            print("---->report generated for ",row['expdt'],row['dt'])
            #exit(1)
        #exit(1)
    pass
if __name__ == "__main__":
    #getFOStocks('2024-10-31')
    ret=getOptionChain('NIFTY','2024-10-31','2024-10-17')
    print(ret)
    #genMostLiquidSymbols('2024-10-31')
    #x=getAOPReport('2024-10-31','2024-10-11','Nifty50','',1,True)
    #print(x)
    #runAOPBatch()



