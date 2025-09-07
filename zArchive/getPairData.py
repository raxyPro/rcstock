#-----------program to fetch yahoo data and update into table
#22-Aug-21 ---- Program is not working

from pandas_datareader import data
import matplotlib.pyplot as plt
import pandas as pd
from sqlalchemy import create_engine
import pystock_conf as PYC

def getTicketsfromExcel():
    sql = "select nseCode from tblstockmaster where fostock='Y'"
    #sql = "select nseCode from tblstockmaster where nse50='Y'"

    r, ds = PYC.getData(sql)
    #print(type(ds))
    l = []
    l.append("^nsei")
    l.append("^nsebank")
    for s in ds:
        l.append(s['nseCode']+".NS")
    #print(l)
    #exit(1)
    return l


    #p = 'C:\\Users\\Rampal\\Google Drive\\A-Learning\\PairTrading-KundanKishor\\Pair.xls'
    #df = pd.read_excel(p)
    #print(df["NSECode"])
    #l = []
    #for r in df["NSECode"]:
    #    l.append(r)
    return l

def data_found(sym):
    #dbConnection.execute(f"DELETE FROM tblyahoo where sym='{sym}'")
    #print(f"{tblname} Successfully Cleaned")
    df = pd.read_sql(f"select * from {tblname} where sym='{sym}'", dbConnection)
    index = df.index
    number_of_rows = len(index)
    if number_of_rows > 0:
        return True
    else:
        return False

def update_data_in_table(csvflname,sym):
    df = pd.read_csv(csvflname)
    #df["sym"] = "HCLTECH"
    sym=sym.replace('.NS','')
    df.insert(0, "sym", sym)
    df.insert(0, "id", 0)

    df.rename(columns={"Open":"price_open","Date": "data_dt", "High": "price_high","Low":"price_low","Close":"price_close","Volume":"price_vol","Adj Close":"a_c"},inplace=True)
    #print(df)
    try:
        df1 = df.to_sql(tblname, dbConnection, if_exists='append', index=False, schema=db)
        df = pd.read_sql(f"select * from {tblname} where sym='{sym}'", dbConnection)
        index = df.index
        number_of_rows = len(index)
        print(number_of_rows, " imported Successful")
    except ValueError as vx:
        print(vx)
    except Exception as ex:
        print(ex)
    else:
        print("Table %s created successfully." % tblname);
    finally:
        pass
        #dbConnection.close()




#tickers=["ACC","AMARAJABAT","AMBUJACEM","APOLLOTYRE","ASIANPAINT","AUROPHARMA","AXISBANK","BAJAJFINSV","BAJFINANCE","BALKRISIND","BANDHANBNK","BERGEPAINT","DLF","ESCORTS","EXIDEIND","FEDERALBNK","GAIL","GODREJPROP","GRASIM","HCLTECH","HDFCBANK","HINDALCO","HINDPETRO","ICICIBANK","INDUSINDBK","INFY","IOC","JSWSTEEL","KOTAKBANK","LT","MOTHERSUMI","MRF","NTPC","ONGC","PFC","RBLBANK","RECLTD","SUNPHARMA","SUNTV","TATAMOTORS","TATASTEEL","TCS","TECHM","ULTRACEMCO","WIPRO","ZEEL"]
tickers = getTicketsfromExcel()
#tickers=['ADANIPORTS.NS']

#tickers=["^DJI"]

#tickers = ['HCLTECH.NS', 'INFY.NS']
# We would like all available data from 01/01/2000 until 12/31/2016.
# User pandas_reader.data.DataReader to load the desired data. As simple as that.
#panel_data = data.DataReader(tickers, 'yahoo', start_date, end_date)
#print(panel_data)


start_date = '2020-01-01'
end_date = '2021-03-31'

tblname="tblyahoo"
db = 'rcpro'
sqlEngine = create_engine(f'mysql+pymysql://root:@127.0.0.1:3406/{db}', pool_recycle=3600)
dbConnection = sqlEngine.connect()
print("Connection Successfull")

for t in tickers:
    print(t)
    c = f"data\{t}.csv"
    try:
        if data_found(t) == False:
            panel_data = data.DataReader(t, 'yahoo', start_date, end_date)
            #panel_data = data.DataReader(t, 'yahoo', start_date, end_date)
            #panel_data.to_csv(c)
            update_data_in_table(c,t)
            print("data updated for ", t)
        else:
            print("Data Found")
    except Exception as e:
        print(e)

dbConnection.close()

