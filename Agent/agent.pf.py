import agent_config as ac
data_dir=ac.get_config()['datafiles']
pf_file=data_dir   + "\\master\\pf_master.xlsx"
tdt,pdt=ac.getTradeDates()
print("Trade Date is " , tdt)
import pandas as pd

df=pd.read_excel(pf_file)
print(df.head(2))
newdf=pd.DataFrame()
newlist=[]
newdict={}

#import srv_db as sdb
#res,df_lst=sdb.getDF('select sym,lst,dt from tblcm where dt="'+str(tdt.date())+'" and ss="EQ"')
#print(df_lst.head(2))

df_lst=pd.read_csv(data_dir+"\\master\\latest_bse_data.csv")
print(df_lst.head(2))

df_sym=pd.read_csv(data_dir+"\\master\\stock_master.csv")
print(df_sym.head(2))

for index, row in df.iterrows():
    #print(row)
    nsecode=str(row['nsecode']).upper()
    stkname=name=df_sym[df_sym['ncode']==nsecode]['sname']
    stkname=stkname.values[0] if len(stkname)>0 else 'NA'
    print(nsecode,stkname)
    qty=float(str(row['qty']).replace(',', ''))
    avg=float(str(row['avg']).replace(',', ''))
    #lst_arr = df_lst[df_lst['sym'] == nsecode]['lst'].values
    #lst = float(lst_arr[0]) if len(lst_arr) > 0 else 0.0
    lst=df_lst[df_lst['TckrSymb']==nsecode]['LastPric']
    lst=lst.values[0] if len(lst)>0 else float('0.0')
    print(lst)
    dt=tdt.date()
    pl=(lst-avg)*qty
    plper=((lst-avg)/avg)*100 if avg!=0 else 0
    plper=round(plper,2)
    newdict={
        'code': nsecode,
        'name': stkname,
        'qty': qty,
        'avg': avg,
        'lst': lst,
        'dt': dt,
        'pl': pl,
        'plper': plper
    }
    newlist.append(newdict)
newdf=pd.DataFrame(newlist)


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
