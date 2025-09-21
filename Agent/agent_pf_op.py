import agent_config as ac

tdt,pdt=ac.getTradeDates()
print("Trade Date is " , tdt)
import pandas as pd
import time


def getpf():
    pf_file=ac.data_dir   + "\\master\\pf_master.csv   "
    df=pd.read_csv(pf_file)
    df.columns = [x.lower().strip() for x in df.columns]; 
    df['ltp'] = 0.0
    df['pl'] = 0.0
    df['plper'] = 0.0
    df['ldt'] = ''
    df['name'] = ''
    #print(df.head(10))
    print("portfolio file is loaded")

    #exit(1)

    bse_dir=(ac.data_dir+"\\nsefiles\\2025\\")
    df_lst=pd.read_csv(bse_dir+"BhavCopy_BSE_CM_0_0_0_20250919_F_0000.CSV")
    #df_lst.columns = [x.lower().strip() for x in df_lst.columns]; 
    print("latest bse data loaded the date is ",df_lst['TradDt'].max())



    df_sym=pd.read_csv(ac.data_dir+"\\master\\stock_master.csv")
    df_sym.columns=[x.lower().strip() for x in df_sym.columns]
    print("stock master data loaded the date is ")

    # Check if all values in 'FinInstrmNm' column are of type int64
    #df_lst=df_lst[df_lst['TckrSymb']=='AFFLE']
    #print(df_lst)
    #exit(1)

    for index, row in df.iterrows():
        #print(row)
        
        #print(type(stcode),stcode)
        exg=str(row['exg']).strip()
        if exg=='nse':
            stcode=str(row['nsecode']).strip().upper()
        else:
            stcode=int(row['bsecode'])
        
        #stkname=name=df_sym[df_sym['ncode']==nsecode]['sname']
        #stkname=stkname.values[0] if len(stkname)>0 else 'NA'
        

        qty=float(str(row['qty']).replace(',', ''))
        avg=float(str(row['avg']).replace(',', ''))
        #lst_arr = df_lst[df_lst['sym'] == nsecode]['lst'].values
        #lst = float(lst_arr[0]) if len(lst_arr) > 0 else 0.0
        stkname=""  

        if exg=='nse':
            df1=df_lst[df_lst['TckrSymb']==stcode]
        else:
            
            df1=df_lst[df_lst['FinInstrmId']==stcode]

        
        stkname=df1['FinInstrmNm'].values[0] if len(df1['FinInstrmNm'].values) > 0 else 'NA'
        lst=df1['LastPric'].values[0] if len(df1['LastPric'].values) > 0 else 0.0
        dt= df1['TradDt'].values[0] if len(df1['TradDt'].values) > 0 else tdt.date(1900,1,1)

        if df1.empty:
            print(len(df1),stcode,exg)

        dt=tdt.date()
        pl=(lst-avg)*qty
        plper=((lst-avg)/avg)*100 if avg!=0 else 0
        plper=round(plper,2)
        df.iloc[index, df.columns.get_loc('ltp')] = lst
        df.iloc[index, df.columns.get_loc('pl')] = pl
        df.iloc[index, df.columns.get_loc('plper')] = plper
        df.iloc[index, df.columns.get_loc('ldt')] = pd.to_datetime(dt).strftime('%d-%b')
        df.iloc[index, df.columns.get_loc('name')] = stkname
    return df

def savedf2csv(df,fl):
    for attempt in range(30):
        try:
            df.to_csv(ac.data_dir + f"\\master\\{fl}", index=False)
            print("File saved successfully.")
            break
        except PermissionError:
            print(f"Attempt {attempt+1}: File is open. Please close it. Retrying in 1 second...")
            time.sleep(1)
        else:
            print("Failed to save file after 30 attempts. Please close the file and try again.")
def getltp(cont):
def getic_op():
    import sqlite3
    dbpath=ac.data_dir + '\\master\\brkfiles.db'
    conn=sqlite3.connect(dbpath)
    sql="select * from ictradefo where status='open'"
    
    
    df=pd.read_sql_query(sql, conn)
    #df['cont']=df['cont'].str.lower()
    # Split 'cont' field and create new columns: typ, ic, exp, stk, r
    cont_split = df['cont'].str.split('-', expand=True)
    df['typ'] = cont_split[0]
    df['ic'] = cont_split[1]
    # Combine 2, 3, 4 to form expdt (expiry date string)
    # Combine 2, 3, 4 to form expdt (expiry date string)
    expdt_str = cont_split[2] + '-' + cont_split[3] + '-' + cont_split[4]
    df['exp'] = pd.to_datetime(expdt_str, format='%d-%b-%Y').dt.strftime('%d-%b-%y')
    df['stk'] = cont_split[5]
    df['r'] = cont_split[6]+cont_split[7]
    
    # Adjust qty if act is 'Sell'
    #df['qty'] = df.apply(lambda x: x['qty'] *  -1 if str(x['act']).strip().lower() == 'sell' else x['qty'], axis=1)
    df['prem'] = df['qty'] * df['avg'] 
    cols=[ 'ic', 'typ', 'act', 'stk', 'r','exp','act', 'qty', 'avg', 'prem','strg','ee']
    
    df=df.query('cont=="OPT-NIFTY-30-Sep-2025-24000-P-E-I"')
    print(df[cols])
    # Group by and aggregate qty and prem
    grouped = df.groupby(['cont'])
    for name, group in grouped:
        pos_list=[]
        pos={}
        cont=name[0]
        pos['Position']=posname
        print(f"Group: {posname}")
        sorted_group=group.sort_values(by='oref', ascending=True)
        profit_booked=0
        prem_in=0
        prem_out=0
        ent_qty=0
        exi_qty=0
        avg=0
        pos_type=""
        for index, row in sorted_group.iterrows():
            #print(row['act'], row['qty'], row['avg'], row['prem'],row['ee'])
            if row['act']=='Sell':
                prem_in=prem_in + row['prem']
            if row['act']=='Buy':
                prem_out=prem_out + row['prem']
            if row['ee']=="ent":
                if pos_type=="":
                    pos_type=row['act']
                ent_qty=ent_qty+row['qty']
            if row['ee']=="exit":
                profit_booked=profit_booked - row['prem']
                exi_qty=exi_qty + row['qty']
        pos['pos']=pos_type
        #pos['profit_booked']=profit_booked
        pos['entQ']=ent_qty
        pos['exiQ']=exi_qty
        pos['inPrem']=prem_in
        pos['outPrem']=prem_out
        pos['openQty']=ent_qty - exi_qty
        pos['netPrem']=prem_in - prem_out
        pos['ltp']=getltp(cont)
        pos['pl']=pos['ltp']*pos['openQty'] - pos['netPrem']
        pos_list.append(pos)
        #print(type(group))
        #print("-" * 40)
    # Calculate avg as sum(prem) / sum(qty)
    pos_df=pd.DataFrame(pos_list)
    print(pos_df)
if __name__ == "__main__":
    #newdf=getpf()
    #savedf2csv("pf_pl.gen.csv")

    getic_op()
