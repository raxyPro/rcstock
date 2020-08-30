# --- generate portfolio from trade book
# -- the trade book from icici bank should be downloaded and kept in location where this program can access
# -- for the sake of simplicity, the portfolio is constructed from the scratch
# -- does not support the partial closure

import mysql.connector
import csv
from datetime import datetime
import pystock_conf as PYC
import upd_pfdata as UPD

# ---------- Start Main Function
def doMainProcess(loc):
  mydb = PYC.getMSCon()
  c = mydb.cursor()  #FetchTask(mydb)

  c = mydb.cursor()
  c.execute ("delete from tblportfolio where ac='Nilesh'")
  c.execute("select id,pf,ac,tdt,ic_code,bs,tqty,bprice,oref  from tbltradebook where ac='Nilesh' \
    and tdt>='2020-06-12' order by tdt,oref")
  res = c.fetchall()
  for r in res:  
    id1=r[0]
    pf=r[1]
    ac=r[2]
    tdt=r[3]
    st=r[4]
    bs=r[5]
    qt=r[6]
    rt=r[7]
    brf=r[8]
    if (bs=='B'):
      sql = "insert into tblportfolio (status,ac,iccode,sDate,qty,bPrice,BuyOrderRef) "
      sql = sql + f"values ('O','{ac}','{st}','{tdt}',{qt},{rt},'{brf}')"
      print(f"--adding position {st} {tdt}")
      c1 = mydb.cursor()
      c1.execute(sql)
      mydb.commit()
      c1.execute (f"update tbltradebook set PF='Y' where id={id1}")
      c1.close()
      
    if (bs=='S'):
      sql = f"select id,status,ac,iccode,sdate,qty,bprice,SellOrderRef,ISNULL(qSettle) \
        from tblportfolio where ac='{ac}' and status='O' and iccode='{st}' order by sdate "
      c2 = mydb.cursor()
      c2.execute(sql)
      res1 = c.fetchall()
      qt_sell = qt
      qt_bal = qt_sell
      for r1 in res1: 
        #print(r)
        id2=r1[0]
        qt_buy=int(r1[5])
        sref = r1[7]
        qt_Settle = int(r1[8])
        qt_buy = qt_buy - qt_Settle
        #- identify quantity that can be settled now
        qt_settle = 0
        if (qt_bal >= qt_buy):
          qt_settle  = qt_buy
          qt_Bal=qt_bal-qt_settle
          status="C"
        else:
          qt_settle  = qt_bal
          qt_ba = 0 
          status="P"
        sql=f"update tblportfolio set status='{status}',sPrice={rt},qSettle = {qt_settle},SellOrderRef=SellOrderRef+'{brf}' where id={id2}"  
        print(sql)
        print(f"Closing Position {st} {qt_bal} {status}")
        c2.execute(sql)
        mydb.commit()
  c.close()
  mydb.close()
  UPD.updateportfolio()
  
if __name__ == "__main__":
  #doMainProcess("local")
  doMainProcess("Remote")