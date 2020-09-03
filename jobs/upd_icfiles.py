import os
import shutil  
import time
from datetime import datetime
import upd_tb_fo as tb_fo
import upd_tb as tb
import pystock_conf as PYC

def upd_ic_pf(f,dt):
    if (PYC.exeSQL("delete from data_icpf")):
        print("Existing portfolio cleaned")
    else:    
        print("Attention Error")
        
    fl = open(f,"r")
    print("ICICI Bank Portfolio Date")
    print("")
    for x in fl:
        a = x.split(",")
        ic = a[0]
        if ic == 'Stock Symbol': #first row that contains header
            continue
        #print(x)
        #ACC,ACC LIMITED,INE012A01025,20,1264.70,1272.00,+ 1.49,25294.00,25440.00,-373.00,-6820.38,8499.84,146.00,0.58,        
        ic,st,isin,qt,bp,cmp= a[:6]

        sql="INSERT INTO data_icpf (id, tdt, iccode, stname,isin, tqty, bprice, cprice) "
        sql = sql + f"VALUES (NULL, '{dt}', '{ic}', '{st}','{isin}', {qt}, {bp}, {cmp})"
        print(sql)
        if (PYC.exeSQL(sql)):
            #print("record inserted.")
            pass
        else:    
            print("Attention Error")
            break
    fl.close()

fdir = r'C:\Users\Rampal\Downloads'
tdir = r'C:\Users\Rampal\Downloads\Processed'
#print(fdir)
files=os.listdir(fdir)
#print(type(files))
#print(len(files))
#print(files)
dt = datetime.now()

#print(dt.strftime("%A"))
#print(dt.strftime("%a %b %d %H:%M:%S %Y"))
print("Start Processing Files............")
t=""
c=0
p = "Process Broken"
for fl in files:
    
    if fl.endswith(".csv"):
        pass
    else:
        continue

    f = fdir +  '\\'  + fl
    t = tdir +  '\\'  + fl
    
    #print(os.stat(f))
    
    d=time.ctime(os.path.getmtime(f))  #'Mon Jul 27 13:08:44
    dt=datetime.strptime(d,"%a %b %d %H:%M:%S %Y")
    d = dt.strftime("%Y-%m-%d")
    if "_fnotradebook" in f.lower():
        c=c+1
        print(f,"FNO Trade Book for "  ,d )
        tb_fo.doMainProcess(f)
        print(f,"file processed")
        dest=shutil.move(f,t)
        print("File  Moved",  f,t,dest)
        #break
        
    if "_tradebook" in f.lower():
        c=c+1
        print(f,"Cash Trade Book for ",d )
        tb.doMainProcess(f)
        print(f,"file processed")
        dest=shutil.move(f,t)
        print("File  Moved",  f,t,dest)
        
    if "_portfolioeqtsummary" in f.lower():
        c=c+1
        print(f,"Portfolio Summary for ",f,d)
        upd_ic_pf(f,d)
        print(f,"file processed")
        dest=shutil.move(f,t)
        print("File  Moved",  f,t,dest)
        #break
    p = "Process Completed"
print(f"{p} {c}............")
"""
print('File         :', __file__)
print('Access time  :', time.ctime(os.path.getatime(__file__)))
print('Modified time:', time.ctime(os.path.getmtime(__file__)))
print('Change time  :', time.ctime(os.path.getctime(__file__)))
print('Size         :', os.path.getsize(__file__))    
"""
"""
for r, d, f in os.walk(fdir):
    for name in f:
        print(name)
"""