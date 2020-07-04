#service to return the rc data missions task and etc

import json
import os
import sys
import bson
#from bson import json_util

# insert at 1, 0 is the script path (or '' in REPL)
p="C:\\Users\Rampal\\Dropbox\\AppDev\\Projects\\rcpro.in\\autoJobs"
#print(p)
sys.path.insert(0, p)
import pystock_conf as pConf
def getPortfolio():
    mydb = pConf.getMSCon()
    con = mydb.cursor(dictionary=True) 
    #con = mydb.cursor()
    

    ac="Nilesh"
    con.execute(f"select * from tblPortfolio where ac='{ac}' ")
    res = con.fetchall()
    
    row_headers = []
    for x in con.description:
        print(x)
        row_headers.append(x[0])
    print(row_headers)
    #row_headers=[x[0] for x in con.description] #this will extract row headers // get the 
    print(row_headers)

    #print(row_headers)
    #print(row_headers.join(res))
    #res1=json.dumps(res)
    res1 = "{stocks :" + str(res) + "}"
    res1 = res1.replace("datetime.datetime","Date")
    res1 = res1.replace("datetime.date","Date")
    #res1=json.dumps(res1)
    #res1=json.dumps(res, default=bson.json_util.default)
    res1=json.dumps(res, indent=4, sort_keys=True, default=str)
    
    print(res1)
    
    #json.dumps(res1)
    print(type(res1))
    return res1
    #print(type(res))
    #print(f"json: {json.dumps(res)}")

    '''
    json_data=[]
    for result in res:
        json_data.append(dict(zip(row_headers,result)))
    return json.dumps(json_data)
    '''

    

if __name__ == "__main__":
    res=getPortfolio()
    print(type(res))
    #print(res)
