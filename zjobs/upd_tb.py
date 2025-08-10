#updtb
#update trade book
#download tradebook and name the file as 6500002976_tradeBook.csv and run this program

import mysql.connector
import csv
from datetime import datetime
import pystock_conf as PYC



# ---------- Start Main Function
def doMainProcess(f):
  mydb = PYC.getMSCon()
  c = mydb.cursor()  #FetchTask(mydb)
  #--open the trade book CSV
  
  trd_file = f
  #trd_file = PYC.getDataPath() + "tradebook.csv"

  f = open(trd_file,"r")

  #r = f.readlines()
  #print(r)

  c = mydb.cursor()
  #print(type(f))
  print("updating tradebook")
  print("")
  for x in f:
    print(x)
    a = x.split(",")
    #print(len(a))
    dt = a[0]
    if dt == 'Date': #first row that contains header
        continue
    ic = a[1]
    bs = a[2][0]  # buy or sell
    qt = a[3]  #
    rt = a[4]  # transaction rate
    tv = a[5]  # transaction value 
    rf = a[6]  # order reference
    br =  round(float(a[15]),2) # brokerate
    #print(dt)
    #brlow line convert a string varlable dt into date variable and then format into string
    #https://www.w3schools.com/python/python_datetime.asp
    dt1 = datetime.strptime(dt, '%d-%b-%Y').strftime('%Y-%m-%d')
    ldt = datetime.today().strftime('%Y-%m-%d')
    str = f" Date is {dt} and Stock is {ic}"
    print(str)
    sql = f"select id,ic_code,brk,oref from tbltradebook where oRef='{rf}'"
    c.execute(sql)
    res=c.fetchall()
    if (len(res)>0):
      #print(type(res[0]))
      id1=res[0][0]
      br1=res[0][2]
      if (br1==0):
        sql = f"update tbltradebook set brk={br} where id={id1}"
        c.execute(sql)
        mydb.commit()
        print(f" brokerage updated from {br1} to {br} {ic}")
      else:
        pass
        print(f" Order is found {rf} but no update is done")

    else:
      print(f" Order is Not found {rf} {ic}")
      sql="INSERT INTO tbltradebook (id, tdt,pf, ic_code, bs, tqty, bprice, tval, oref, brk, logDate, remark) "
      sql = sql + f"VALUES (NULL, '{dt1}', 'N','{ic}', '{bs}', {qt}, {rt}, {tv}, '{rf}', {br}, '{ldt}', 'Record Created Through Python Script')"
      print(sql)
      c.execute(sql)
      mydb.commit()
      print(c.rowcount, "record inserted.")

  f.close()
  mydb.close()

if __name__ == "__main__":
  f=r'C:\Users\Rampal\Downloads\6500002976_tradeBook (1).csv'
  doMainProcess(f)