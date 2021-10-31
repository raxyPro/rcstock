#this file gets called from the scheduler
#Schedule Test File
import rcpro_config as RCF
import sys
#print (sys.argv)
#print (len(sys.argv))
dpath = RCF.getDataDir()
print(dpath)
int1 = 0
if len(sys.argv)>1 :
    int1 = sys.argv[1]

e=RCF.getEnv()
from datetime import datetime
dt = datetime.now()
fl = open(f"{dpath}sch_test.txt","a+")
fline = f"Interval {int1} Minute - Schedule Testing {e} {dt} \n"

print(fline)
fl.write(fline)
fl.close