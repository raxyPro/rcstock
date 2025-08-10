#update latest portfolio quote from stockdata table
#the value from stock data gets from updateQuoteFromGoogle

import mysql.connector
import csv
from datetime import datetime
from decimal import Decimal
import pystock_conf as pyConf

def updateportfolio():

  mydb = pyConf.getMSCon()
  c = mydb.cursor()
  sql = """SELECT p.id as PID,p.iccode,s.nsecode,s.stName , p.bprice, p.qty from tblportfolio p
  LEFT Join tblstockmaster s ON p.iccode = s.iccode
  """

  c.execute(sql)
  res = c.fetchall()


  for r in res:  
    id1=r[0]
    ic=r[1]
    ns=r[2]
    st=r[3]
    bPrice=r[4]
    qt=r[5]

    sql = f"select nsecode,o_c,data_dt from stockdata where nsecode='{ns}'"
    c.execute(sql)
    res1 = c.fetchall()
    
    if not res1:
      continue
    
    #print(res1)
    x=res1[0]
    uPrice = x[1]

    uDate = x[2]

    iamt = bPrice * qt 
    vamt = uPrice * qt 
    
    pl = vamt - iamt
    plp = (pl/iamt) * 100

    sql=f"update tblportfolio set stname='{st}',uDate='{uDate}',visualDate='{uDate}',uPrice={uPrice},"
    sql = sql + f"pl={pl},plp={plp},invAmt={iamt},valAmt={vamt} where id={id1}"
    #print(sql)
    e_res=c.execute(sql)
    mydb.commit()
    print(f"{st} data updated {uDate} {uPrice}")
  c.close()
  mydb.close()


if __name__ == "__main__":

  updateportfolio()