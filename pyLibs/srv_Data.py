



def generate_html_table(df, table_id="myTable", table_class="my-table"):

    # Start the table with an ID and class
    html = f'<table id="{table_id}" class="{table_class}" border="1">\n'
    
    # Add table headers
    html += "  <tr>\n"
    for column in df.columns:
        html += f"    <th>{column}</th>\n"
    html += "  </tr>\n"
    
    # Add table rows
    for _, row in df.iterrows():
        html += "  <tr>\n"
        for column, value in row.items():
            if pd.api.types.is_numeric_dtype(type(value)):
                value = f"{value:,.2f}"
                html += f"    <td style='text-align:right;'>{value}</td>\n"
            else:
                html += f"    <td>{value}</td>\n"
        html += "  </tr>\n"
    
    # Close the table
    html += "</table>"
    
    return html



def geticCodes():
    import srv_breeze as sb
    import pystock_conf as pc
    import pandas as pd
    isec = sb.getBreezeKey('icRax') 
    mydb = pc.getMSCon()
    con = mydb.cursor()
    con.execute("select * from tblstockmaster where nsecode is not null and ic_code is null limit 1000;")
    rows = con.fetchall()
    for row in rows:
        ncode=row[1]
        ic_code=isec.get_names(exchange_code = 'NSE',stock_code = ncode)
        if 'Error' in ic_code:
            print("Error ",ncode,ic_code)
        else:
            i=ic_code['isec_stock_code']
            n=ic_code['company name'][:100]
            print(ncode,i,'-',n)
            con.execute("update tblstockmaster set ic_code=%s,ic_name=%s where nsecode=%s",(i,n,ncode))
            mydb.commit()   
    con.close()
    mydb.close()

    
def getGroups():
    #https://www.nseindia.com/products-services/indices-nifty50-index

    def csv2db(csv_file,grp):
        f=rf"C:\Users\Hp\OneDrive\nseZips\2024\{csv_file}.csv"
        df = pd.read_csv(f)
        con.execute(f"delete from tblgroup where grp='{grp}'")
        l=[]
        for index,row in df.iterrows():
            ncode=row['Symbol']
            l.append((ncode,f'{grp}'))
        sql_to_insert = "INSERT INTO tblgroup (ncode,grp) VALUES (%s,%s)"
        con.executemany(sql_to_insert,l)
        print(f"{csv_file} {grp} done")
        mydb.commit()
    def setfoGrp():
        con.execute("delete from tblgroup where grp='NiftyFO'")
        con.execute("insert into tblgroup (ncode,grp) select distinct sym,'NiftyFO' from tblfo where dt=(select max(dt) from tblfo)")
        mydb.commit()
        print("NiftyFO done")
        
    import pandas as pd
    import pystock_conf as pc
    mydb = pc.getMSCon()
    con = mydb.cursor()
    #con.execute("delete from tblgroup where grp='{grp}'")
    #mydb.commit()
    #exit(1)
    csv2db("ind_nifty50list","Nifty50")
    csv2db("ind_nifty500list","Nifty500")
    csv2db("ind_bse30","bse30")
    setfoGrp()    
    con.close()
    mydb.close()
    return True

    

if __name__ == "__main__":
    #ocDictBreeze_nifty50()
    #getFOdf("09-Jul-24 
    getGroups()