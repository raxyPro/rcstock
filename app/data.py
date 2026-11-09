import pandas as pd 
import numpy as np

def doDataAction(args,frms):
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
    if rep=="op":   
        import srv_breeze as sb  
         
        try:
            isec = sb.getBreezeKey("icRax")
            l,d=sb.getPFPos(isec)
            print(l,d)
            #tbl=d.to_html(index=False, justify='center', classes='my-table')   
            tbl=generate_html_table(d, table_id="myTable", table_class="my-table")
            response = {
                "status": "OK",
                "line": "Portfolio Position Generated Successfully",
                "data": f"{tbl}"
            }            
            return response
        except Exception as e:
            return str(e)

    if rep=="oc":   
        import srv_breeze as sb  
        import srv_breeze2 as sb2 
        try:
            print(frms)
            ic=frms["sel_sym"]
            exp=frms["sel_exp_dt"]
            #cp=frms["sel_cp"]
            print(ic,exp,"ih")
            isec = sb.getBreezeKey("icRax")
            print(isec)
            cf,pf=sb2.getOptionChain(isec,ic,exp)
            print(cf)
            tblc=generate_html_table(cf, table_id="tbl_oc_call", table_class="my-table")
            tblp=generate_html_table(pf, table_id="tbl_oc_put", table_class="my-table")

            response = {
                "status": "OK",
                "line": "Option Chain Generated Successfully",
                "data": f"{tblc} <br> {tblp}"
            }            
            return response
        except Exception as e:
            return str(e)

    return "No Action"

if __name__ == '__main__':
    import srv_breeze as sb
    ac="icRax"
    key="50941389"
    print(ac,key)
    try:
        sb.genSaveBreezeKey(ac,key)
        print("Key set successfully")
    except Exception as e:
        print(str(e))
    pass
