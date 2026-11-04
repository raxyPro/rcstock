import os
print(os.name)
#cfg=os.environ['RC-PATH']

import sys,os.path
print (sys.path)
for p in sys.path:
    #print(p)
    pass
#THIS_DIR = dirname(__file__)

"""
import config as confp 
kite_config=dict(
a = 'rampal',
b = 'singh'
)
print(kite_config['a'])
import os
if os.name=="nt":
    sep="\\"
else:
    sep="//"
try:
    config_home=os.environ['RC-HOME']
    print(config_home)
    config_file=config_home +  "config" + sep + "rc.txt"
    f = open(config_file)
    rcfg = f.read()
    print(rcfg)
    f.close()
except Exception as e:
    print("Error",str(e))
"""    