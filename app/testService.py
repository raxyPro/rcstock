def testService(): 
    try:
        #a=1/0
        import pystock_conf as pc
        res,df=pc.getDF("select * from tblfo limit 50000;")
        df.reset_index(drop=True, inplace=True)
        df.index.name="sno"
        return  df.iloc[:, :15].to_html()
    except Exception as e:
        return str(e)