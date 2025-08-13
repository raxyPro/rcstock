import pandas as pd 
import numpy as np
import importlib

def doAdminAction(args,frms):
    import srv_breeze as sb  
    import srv_breeze2 as sb2 
    importlib.reload(sb)
    importlib.reload(sb2)
    params = args.get('par')
    
    rep=params.split(',')[0]
    print(rep)
    if rep=="test":
            response = {
                "status": "OK",
                "line": "Server is up and running",
                "data": ""
            }
            return response
    if rep=="sbk":
        import srv_breeze as sb
        ac=frms['txt_ac']
        key=frms['txt_key']
        print(ac,key)
        try:
            sb.genSaveBreezeKey(ac,key)
            response = {
                "status": "OK",
                "line": "Key set successfully",
                "data": ""
            }
            return response
            
        except Exception as e:
            response = {
                "status": "OK",
                "line": f"{str(e)}",
                "data": ""
            }
            return response


    if rep=="oc" or rep=="oc_all":   
        return admin_oc(frms,get_all=True)
        
    if rep=="op":    
        return admin_op()      

    if rep=="go":    
        return admin_go(frms)      

    return "No Action"

def admin_go(frms):
    import srv_histdata as hd
    try:
        importlib.reload(hd)
        clshd = hd.clsHistData()

        ic = frms["sel_sym"]
        intv=frms["sel_int"]
        

        res, tbl = clshd.getHistDataCashhtml(ic, intv)
        if res:
            response = {
                "status": "Success",
                "line": "Historical Data Retrieved Successfully",
                "data": f"{tbl}"
            }
        else:
            response = {
                "status": "Fail",
                "line": "Failed to Retrieve Historical Data",
                "data": ""
            }
        return response
    except Exception as e:
        response = {
            "status": "Fail",
            "line": f"Error in retrieving historical data: {str(e)}",
            "data": ""
        }
        return response


def admin_oc(frms,get_all=False):
    try:
        import app25.srv_optionchain as oc
        importlib.reload(oc)
        clsoc=oc.clsOptionChain()

        ic=frms["sel_sym"]
        exp=frms["sel_exp_dt"]
        print(ic,exp)
        if get_all==True:
            res,tbl=clsoc.getAllExpOC(ic)
        else:
            res,tbl=clsoc.getOChtml(ic,exp)
        #print(cf)
        if res:
            response = {
                "status": "Success",
                "line": "Option Chain Generated Successfully",
                "data": f"{tbl}"
            }            
        else:
            response = {
                "status": "Fail",
                "line": "Option Chain Generated Failed",
                "data": ""
            }    
        return response
    except Exception as e:
        return str(e)

def admin_op():
    import app25.srv_openpos as op
    importlib.reload(op)
    clsop=op.clsOpenPos()

    #this method is more of less production method
    #from srv_openpos import clsOpenPos
    #clsop=clsOpenPos()
    try:
        tbl_op=clsop.getPFHtml()
        #tbl_op=clsop.getTestHTML()
        print("hi-response recieved")
        response = {
            "status": "OK",
            "line": "Portfolio Position Generated Successfully",
            "data": f"{tbl_op} "
        }            
        return response
    except Exception as e:
        response = {
            "status": "Fail",
            "line": f"error in generating portfolio position{e}",
            "data": f"{e} "
        }            
        return str(e)   
def admin_go(frms):
    pass
    



if __name__ == '__main__':
    admin_op()

    