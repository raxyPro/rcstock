from datetime import datetime
from time import gmtime, strftime
import time
import os
import pytz 

d=datetime.now()
d1=datetime(2009, 1, 6, 15, 8, 24, 78915)
print(d)


print("\nGMT: "+time.strftime("%a, %d %b %Y %I:%M:%S %p %Z", time.gmtime()))
print("Local: "+strftime("%a, %d %b %Y %I:%M:%S %p %Z\n"))

d2 = strftime("%a, %d %b %Y %H:%M:%S +0800", gmtime())
print(d2)


a=datetime.now().astimezone().isoformat(timespec='minutes')
print(a)
a=datetime.now().astimezone()
print(a)

print(time.tzname)
