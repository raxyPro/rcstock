import ServiceStockQuote as SSQ
import upd_pfdata as UPD
import pystock_conf as PYC

def getStockList(stock_list_type):
    sql=""
    if stock_list_type == "PF":
        sql = f"""SELECT p.id as PID,p.iccode,s.nsecode,s.stName , p.bprice, p.qty from tblportfolio p
        LEFT Join tblstockmaster s ON p.iccode = s.iccode
        """
    if stock_list_type == "FO":
        sql = "SELECT id,iccode,nsecode,lot from tblstockmaster where fostock='Y'"    
    if stock_list_type == "TB":
        sql = "SELECT distinct tb.id,ic_code,s.nsecode from tbltradebook tb Join tblstockmaster s ON tb.ic_code = s.iccode"
    if stock_list_type == "Test":
        sql = "SELECT id,iccode,nsecode,lot from tblstockmaster where fostock='Y' and (nsecode='RELIANCE' or nsecode='SBIN') "    
    res,ds=PYC.getData(sql)
    return ds



def updateStockData(ns,q_dict):

    sql = "select count(*) from stockdata where nsecode='" + ns + "'"
    res,ds=PYC.getData(sql)
    if ds == False:
        sql = f"insert into stockdata(nsecode) values('{ns}') "  
        PYC.exeSQL(sql)
        print(ns + " Inserted")
    #get the ID for the Update
    sql = "select id,nsecode from stockdata where nsecode='" + ns + "'"
    res,ds=PYC.getData(sql)
    id1 = ds[0]['id']

    n = q_dict["Name"]
    d = q_dict["pDate"]
    o = q_dict["Open"]
    h = q_dict["High"]
    l = q_dict["Low"]
    c = q_dict["Close"]
    pp = q_dict["Pclose"]
    h52= q_dict["52-wk high"]
    l52= q_dict["52-wk low"]
    #print(d)
    
    #qstr= q_dict["ResponseStr"]

    qstr= ''

    #print(q_dict)  
    sql = f"update stockdata set nsecode='{ns}',nse_name='{n}',data_dt='{d}',o_p={o},o_h={h},o_l={l}, "
    sql = sql + f" o_c={c},o_prev={pp},h52={h52},l52={l52},googStr='{qstr}' where id={id1}"
    #print(sql)
    try:
      PYC.exeSQL(sql)
      print(ns + " Updated")  
    except:
      print("error....................")
      print(sql)        


def getQuote(symlist):
    for r in symlist:  
        print(r)
        ns=r['nsecode']
        print(ns)
        try:
            q_dict = SSQ.getPriceNSETools(ns)
            #print(q_dict)
            updateStockData(ns,q_dict)
            #print("Success for ",ns)
        except Exception as e:
            print(ns , ":",str(e))
            exit(1)
        #exit(1)

if __name__ == "__main__test":
    #stock_list = getStockList("Test")
    stock_list=[{'nsecode': 'TATAMOTORS'},{'nsecode': 'RELIANCE'}]
    getQuote(stock_list)
if __name__ == "__main__":
    stock_list = getStockList("PF")
    getQuote(stock_list)
    stock_list = getStockList("FO")
    getQuote(stock_list)
    stock_list = getStockList("TB")
    getQuote(stock_list)
    UPD.updateportfolio()
