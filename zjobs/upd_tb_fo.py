#upd_tb_fo
#update trade book (futures and Options)


import mysql.connector
import csv
from datetime import datetime
import pystock_conf as PYC
#import xlrd 


# ---------- Start Main Function
def doMainProcess(f):
  mydb = PYC.getMSCon()
  c = mydb.cursor()  #FetchTask(mydb)
  #--open the trade book CSV
  

  #trd_file = PYC.getDataPath() + "tradebook_fo.csv"
  trd_file = f

  f = open(trd_file,"r")

  #r = f.readlines()
  #print(r)

  c = mydb.cursor()
  #print(type(f))
  print("updating tradebook future and Options")
  print("")
  for x in f:
    a = x.split(",")
    print("a=",a)
    dt = a[0]
    print(dt)
    if dt == 'Trade Date': #first row that contains header
        continue
    if dt == '':
        continue
    cont = a[1]
    #print ("ic-- ",a[1])
    ic = a[1].split("-")[1]
    bs = a[3][0]  # buy or sell , get teh first character
    qt = a[4]  #
    rt = a[5]  # transaction rate
    tv = a[6]  # transaction value 
    rf = a[7]  # order reference
    br =  round(float(a[14]),2) # brokerate
    #print(dt)
    #brlow line convert a string varlable dt into date variable and then format into string
    #https://www.w3schools.com/python/python_datetime.asp
    print(dt)

    dt1 = datetime.strptime(dt, '%d-%b-%y').strftime('%Y-%m-%d')
    ldt = datetime.today().strftime('%Y-%m-%d')
    str = f" Date is {dt} and Stock is {ic}"
    print(str)

    sql = f"select id,ic_code,brk,oref from tbltradebook_fo where oRef='{rf}'"
    c.execute(sql)
    res=c.fetchall()
    if (len(res)>0):
      #print(type(res[0]))
      id1=res[0][0]
      br1=res[0][2]
      if (br1==0):
        sql = f"update tbltradebook_fo set brk={br} where id={id1}"
        c.execute(sql)
        mydb.commit()
        print(f" brokerage updated from {br1} to {br} {ic}")
      else:
        pass
        print(f" Order is found {rf} but no update is done")

    else:
      print(f" Order is Not found {rf} {ic}")
      sql="INSERT INTO tbltradebook_fo (id, tdt,pf, ic_code, cont,bs, tqty, bprice, tval, oref, brk, logDate, remark) "
      sql = sql + f"VALUES (NULL, '{dt1}', 'N','{ic}', '{cont}','{bs}', {qt}, {rt}, {tv}, '{rf}', {br}, '{ldt}', 'Record Created Through Python Script')"
      #print(sql)
      c.execute(sql)
      mydb.commit()
      print(c.rowcount, f"{cont} record inserted.")

  f.close()
  mydb.close()

if __name__ == "__main__":
  #f = PYC.getDataPath() + "tradebook_fo.csv"
  f=r'C:\Users\Rampal\Downloads\7510001407_FNOTradeBook (1).csv'
  doMainProcess(f)