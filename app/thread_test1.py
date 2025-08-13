if __name__ == "__main__":
    #getFOStocks('2024-10-31')
    #getOptionChain('NIFTY')
    #genMostLiquidSymbols('2024-10-31')
    #getAOPReport('2024-10-31','2024-10-11',1)

    import app25.option as op 
    import pystock_conf as pc
    sql="select ncode from tblgroup where grp='NiftyFO'"
    res,df = pc.getDF(sql)
    slist=df['ncode'].tolist()
    grp="NiftyFO"
    for sym in slist:
        expdt='2024-09-26'
        print(f"generating report for {sym} {expdt}")
        sql = f"select distinct expdt,dt from tblfo where expdt='{expdt}' and month(dt)=month(expdt) and year(dt)=year(expdt) order by dt"
        res,df = pc.getDF(sql)
        #print(df)
        #exit(1
        for index, row in df.iterrows():
            print(row['expdt'],row['dt'])
            op.getAOPReport(row['expdt'],row['dt'],grp,sym,1,False)
            print("---->report generated for ",row['expdt'],row['dt'])
            #exit(1)
        #exit(1)
    

