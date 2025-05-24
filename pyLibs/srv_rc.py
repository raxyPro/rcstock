#service to return the rc data missions task and etc
import os
import mainpage as mp

if (os.name=="nt"):
    p="C:\\Users\Rampal\\Dropbox\\AppDev\\Projects\\rcpro.in\\Jobs"
else:
    p="//home//rcprhkdi//rcpro.in//jobs//"
import sys
sys.path.insert(0, p)

import json
import pystock_conf as pConf


def AddTask(frm):
    mydb = pConf.getMSCon()
    con = mydb.cursor(prepared=True) 
    mis = frm['txtmis']
    desc = frm['txtdesc']
    cat = frm['txtcat']
    dt = frm['txtdt']
    pr = frm['frmact']
    st  ="Added"
    print(mis,desc,cat,dt,pr,st)
    sql = "INSERT INTO tbltasks (tms,tgrp,tpr,tdesc,tname,tdate,tstatus,tremark) values (%s, %s, %s,%s, %s, %s,%s, %s)" 
    print(sql)
    con.execute(sql,(mis,cat,pr,desc,'Self',dt,st,''))
    mydb.commit()
    

def getMission():
    mydb = pConf.getMSCon()
    con = mydb.cursor(dictionary=True) 
    #con = mydb.cursor()
    m = 'Move2India'    
    con.execute(f"select * from tbltasks  where tms='{m}' ")
    res = con.fetchall()
    #res1=json.dumps(res, indent=4, sort_keys=True, default=str)
    tdt = mp.dataTable() 
    ret_list = []
    #print(res)
    for r in res:
        ret_dict = {}
        id=r['id']
        tdt.trbegin(id)        
        for cn in r:
            #print(cn)
            ret_dict[cn] = r[cn]
            tdt.addtd(r[cn],"")
        tdt.trend()
        ret_list.append(ret_dict)
    tdt.close()
    return tdt.tstr
    '''
    row_headers = []
    for x in con.description:
        print(x)
        row_headers.append(x[0])
    print(row_headers)

    #row_headers=[x[0] for x in con.description] #this will extract row headers // get the 
    #print(row_headers)
    '''
    
    

    #print(row_headers)
    #print(row_headers.join(res))
    #res1=json.dumps(res)
    #res1 = "{stocks :" + str(res) + "}"
    #res1 = res1.replace("datetime.datetime","Date")
    #res1 = res1.replace("datetime.date","Date")
    #res1=json.dumps(res1)
    #res1=json.dumps(res, default=bson.json_util.default)
    
    #print(res1)
    
    #json.dumps(res1)
    #print(type(res1))
    
    #print(type(res))
    #print(f"json: {json.dumps(res)}")

    '''
    json_data=[]
    for result in res:
        json_data.append(dict(zip(row_headers,result)))
    return json.dumps(json_data)
    '''

    

#if __name__ == "__main__":
    #res=getPortfolio()
    #print(type(res))
    #print(res)
