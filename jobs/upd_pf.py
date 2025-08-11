# --- generate portfolio from trade book
# -- the trade book from icici bank should be downloaded and kept in location where this program can access
# -- for the sake of simplicity, the portfolio is constructed from the scratch
# -- does not support the partial closure
#https://thispointer.com/pandas-4-ways-to-check-if-a-dataframe-is-empty-in-python/
#https://www.shanelynn.ie/using-pandas-dataframe-creating-editing-viewing-data-in-python/
#https://towardsdatascience.com/a-really-simple-way-to-edit-row-by-row-in-a-pandas-dataframe-75d339cbd313

import mysql.connector
import csv
from datetime import datetime
import pystock_conf as PYC
import upd_pfdata as UPD
import pandas as pd

# ---------- Start Main Function
def doMainProcess(loc):
  updatePosition()
  updateportfolio()
  UPD.updateportfolio()
def updatePosition():
  mydb = PYC.getMSCon()
  c = mydb.cursor()  #FetchTask(mydb)

  c = mydb.cursor()
  ac="Nilesh"
  pt='InvPos'
  c.execute (f"delete from tblportfolio where ac='{ac}' and pftype='{pt}'")
  c.execute(f"select id,pf,ac,tdt,ic_code,bs,tqty,bprice,oref  from tbltradebook where ac='{ac}' \
    and tdt>='2020-06-12' order by tdt,oref")
  res = c.fetchall()
  for r in res:  
    print(r)
    id1=r[0]
    pf=r[1]
    tdt=r[3]
    st=r[4]
    bs=r[5]
    qt=r[6]
    rt=r[7]
    brf=r[8]
    if (bs=='B'):
      
      sql = "insert into tblportfolio (status,ac,pftype,iccode,sDate,qty,bPrice,BuyOrderRef) "
      sql = sql + f"values ('O','{ac}','{pt}','{st}','{tdt}',{qt},{rt},'{brf}')"
      print(f"--adding position {st} {tdt}")
      c1 = mydb.cursor()
      c1.execute(sql)
      mydb.commit()
      c1.execute (f"update tbltradebook set PF='Y' where id={id1}")
      c1.close()
      
      
    if (bs=='S'):
      sql = f"select id,status,ac,iccode,sdate,qty,bprice,SellOrderRef,ISNULL(qSettle) \
        from tblportfolio where ac='{ac}' and pftype='{pt}' and status='O' and iccode='{st}' order by sdate "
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
          sql = f"update tblportfolio set status='{status}',sPrice={rt},qSettle = {qt_settle},SellOrderRef=SellOrderRef+'{brf}' where id={id2}"
        else:
          qt_settle  = qt_bal
          qt_bal = 0
          status="O"
          sql=f"update tblportfolio set qty=qty-{qt_settle}, status='{status}',sPrice={rt},qSettle = {qt_settle},SellOrderRef=SellOrderRef+'{brf}' where id={id2}"

        print(sql)
        print(f"Closing Position {st} {qt_bal} {status}")
        c2.execute(sql)
        mydb.commit()
  c.close()
  mydb.close()
  

def updateportfolio():
  #Consolidate the Portfolio
  ac='Nilesh'
  pt='InvPF'
  print("Started Consolidating Portfolio for ", ac)
  sql=f"delete FROM `tblportfolio` WHERE pftype='{pt}' and ac='{ac}'"
  print(sql)
  res=PYC.exeSQL(sql)
  if (res==False):
    print("Error Consolidating Portfolio ", sql)
  print("Reset Consolidated Portfolio Successfully")
  #exit(1)
  # get all the Open investment position
  sql = f"""
  select id,iccode,qty,bprice,sdate,status,qSettle,sprice from tblportfolio where ac='{ac}' 
  and pftype='InvPos' order by iccode
  """
  
  res,dss = PYC.getData(sql)
  print(res,dss)
  for r in dss:  
      ic=r['iccode']
      q=r['qty']
      bp=r['bprice']
      dt1=r['sdate']
      st=r['status']
      q1=r['qSettle']
      sp1=r['sprice']
      
      #print (ic,q,bp,dt1)
      sql = f"select * from tblportfolio where ac='{ac}' and pftype='{pt}' and iccode='{ic}' and status='{st}' order by sDate"
      res1,dss1 = PYC.getData(sql)
      if dss1:
        res1=dss1[0]
        #print(res1)
        #print(q , res1['Qty'])
        bq_tot = q + res1['Qty']
        amt1 = (q * bp) + (res1['Qty'] * res1['bPrice'])
        bp_avg = amt1/bq_tot
        #''
        if st=='C':
          sq_tot = q1 + res1['qSettle']
          amt1 = (q1 * sp1) + (res1['qSettle'] * res1['sPrice'])
          sp_avg = amt1/sq_tot
        else:
            sq_tot=0
            sp_avg=0
        sql  = f"""
        update tblportfolio 
        set qty={bq_tot}, bprice={bp_avg} , qSettle={sq_tot}, sprice={sp_avg} 
        where ac='{ac}' and pftype='{pt}' and iccode='{ic}'
        """


        if PYC.exeSQL(sql)==False:
          print("Error Consolidating Portfolio ", sql)
          exit(1)
      else:
        sql = f"""
        insert into tblportfolio (ac,pftype,iccode,qty,bprice,sdate,status,qSettle,sprice) 
        values ('{ac}','{pt}','{ic}',{q},{bp},'{dt1}','{st}',{q1},{sp1})
        """          
        if PYC.exeSQL(sql)==False:
          print("Error Consolidating Portfolio ", sql)
          exit(1)
        print("insert successfull",sql)
  print("Finished Consolidating Portfolio for ", ac)

if __name__ == "__main__":
  #doMainProcess("local")
  doMainProcess("Remote")
  