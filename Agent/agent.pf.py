import agent_config as ac
data_dir=ac.get_config()['datafiles']
tdt,pdt=ac.getTradeDates()
print("Trade Date is " , tdt)
import pandas as pd
import time


newdf=pd.DataFrame()
newlist=[]
newdict={}

#import srv_db as sdb
#res,df_lst=sdb.getDF('select sym,lst,dt from tblcm where dt="'+str(tdt.date())+'" and ss="EQ"')
#print(df_lst.head(2))

pf_file=data_dir   + "\\master\\pf_master.csv   "
df=pd.read_csv(pf_file)
df.columns = [x.lower().strip() for x in df.columns]; 
df['ltp'] = 0
df['pl'] = 0
df['plper'] = 0
df['ldt'] = pd.NaT
df['name'] = ''
print(df.head(10))
print("portfolio file is loaded")



bse_dir=(data_dir+"\\nsefiles\\2025\\")
df_lst=pd.read_csv(bse_dir+"BhavCopy_BSE_CM_0_0_0_20250918_F_0000.CSV")
#df_lst.columns = [x.lower().strip() for x in df_lst.columns]; 
print("latest bse data loaded the date is ",df_lst['TradDt'].max())



df_sym=pd.read_csv(data_dir+"\\master\\stock_master.csv")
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
    df.iloc[index, df.columns.get_loc('ldt')] = dt
    df.iloc[index, df.columns.get_loc('name')] = stkname
df.to_csv(data_dir + "\\master\\pf_update.csv", index=False)



for attempt in range(30):
    try:
        newdf.to_csv(data_dir + "\\master\\pf_pl.gen.csv", index=False)
        print("File saved successfully.")
        break
    except PermissionError:
        print(f"Attempt {attempt+1}: File is open. Please close it. Retrying in 1 second...")
        time.sleep(1)
else:
    print("Failed to save file after 30 attempts. Please close the file and try again.")

print(newdf)
