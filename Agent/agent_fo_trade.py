from datetime import datetime
import os,numpy as np, pandas as pd
import srv_mysql as sdata

cn = sdata.getEngine()

base_dir = r"C:\Users\Hp\ramsc-od\OneDrive\ADocs\Trading"
t0 = datetime.now()

icici_data={'OpenPos':0,'NiftyOC':0,'BankNiftyOC':0}
#icici_data={'OpenPos':True,'NiftyOC':False,'BankNiftyOC':True}

for k in icici_data:
    if icici_data[k]:
        print("Start icici breeze engine...")
        import srv_trade as st
        st.setBreezeKey("55163173i") #31-Mar-26

if icici_data['OpenPos']:

    print("Loading ICICI Data..........",datetime.now())    
    st.getOpenPosCSV(base_dir)
    print(f"[{(datetime.now()-t0).total_seconds():.1f}s] Open Position Done")

if icici_data['NiftyOC']:    
    print("Loading Option Chain for Nifty")
    sym="NIFTY" #CNXBAN NIFTY
    
    expdt=['07-Apr-2026','13-Apr-2026','21-Apr-2026']
    df=st.getOCLive(sym,expdt)    
    df.to_csv(f"{base_dir}\{sym}_nifty_weeks.csv", index=False)

    expdt=['28-Apr-2026','26-May-2026','30-Jun-2026','29-Sep-2026','29-Dec-2026']
    df=st.getOCLive(sym,expdt)    
    df.to_csv(f"{base_dir}\{sym}_apr-to-dec-option-chain.csv", index=False)


if icici_data['BankNiftyOC']:
    print("Loading Option Chain for Bank Nifty")
    sym="CNXBAN"
    expdt=['30-Mar-2026','28-Apr-2026','26-May-2026','30-Jun-2026']
    df=st.getOCLive(sym,expdt)    
    df.to_csv(f"{base_dir}\{sym}_mar-to-jun-option-chain.csv", index=False)
    print("Loading Option Chain for Bank Nifty")
    print("Loading ICICI Data Completed....",datetime.now())

trade_file = os.path.join(base_dir, "ictrade_logs_for_analysis.csv")

def _file_age_str(fpath):
    mt = os.path.getmtime(fpath)
    age = datetime.now() - datetime.fromtimestamp(mt)
    return (f"{os.path.basename(fpath)}: "
            f"{age.days}d {age.seconds//3600}h {(age.seconds%3600)//60}m old  "
            f"(modified: {datetime.fromtimestamp(mt):%Y-%m-%d %H:%M:%S})")

print(_file_age_str(trade_file))


#df=pd.read_csv(trade_file)
df = pd.read_sql("SELECT * FROM stockdata.tbltrades", cn)
df_s = pd.read_sql("SELECT * FROM stockdata.tradestrg", cn)
df_p = pd.read_sql("select * from param where param_type='tradedef'", cn)
#print(df.head().to_string())
#exit(1)

df=df.query("tcode!='Skip'").copy()
#df.drop(columns=['strg','desc','remark','status', 'val1'],inplace=True)
df['qty'] = df['qty'].astype(int)
df['entp'] = df['entp'].astype(float)
df['value'] = df['entp'] * df['qty']
df["cont"] = df["cont"].astype(str).str.strip()
df["act"] = df["act"].astype(str).str.strip()
df.sort_values(['tcode','tdate'],inplace=True)
dfagg=df.groupby(['tcode','cont'])
all_cont=[]
for cont in dfagg:
    all_cont.append(cont[0])
dfcont=pd.DataFrame(all_cont,columns=['tcode','cont'],index=None)

dfcont["buy_value"] = 0.00
dfcont["sell_value"] = 0.00
dfcont[["buy_qty"]] = 0
dfcont["sell_qty"] = 0
for i, row in dfcont.iterrows():
    cont = row["cont"]
    tcode = row["tcode"]
    buy_mask = ((df["cont"] == cont) &(df["tcode"] == tcode) &  (df["act"] == "Buy")  )
    sell_mask = ( (df["cont"] == cont) & (df["tcode"] == tcode) &   (df["act"] == "Sell")    )
    dfcont.loc[i, "buy_value"] = df.loc[buy_mask, "value"].sum()
    dfcont.loc[i, "sell_value"] = df.loc[sell_mask, "value"].sum()
    dfcont.loc[i, "buy_qty"] = df.loc[buy_mask, "qty"].sum()
    dfcont.loc[i, "sell_qty"] = df.loc[sell_mask, "qty"].sum()

dfcont["pl"] = dfcont["sell_value"] - dfcont["buy_value"]
dfcont["net_qty"] = dfcont["buy_qty"] - dfcont["sell_qty"]

dfcont["flow"] = dfcont["net_qty"].apply(lambda x: "Long" if x > 0 else ("Short" if x < 0 else ""))
dfcont['status']=dfcont['net_qty'].apply(lambda x:"Open" if x!=0 else "Closed")
dfcont['ltp']=0.00

#dfcont.head()
#print(dfcont.query("cont=='OPT-CNXBAN-26-May-2026-54000-P-E-I'").to_string())
#exit(1)
#update open pos
#getting ltp from Open Pos

df_op = pd.read_csv(base_dir + r"\open_pos.csv")
df_op["cont"] = df_op["cont"].astype(str).str.strip()
#print(df_op['cont'])
#print(df_op['cont'].str.len())
for i, row in dfcont.iterrows():
    cont = row["cont"]
    #print(cont,len(cont))
    tcode = row["tcode"]
    mask=df_op['cont']==cont
    resdf=df_op.query(f"cont=='{cont}'")
    #print(resdf)
    if len(resdf)>0:
       dfcont.loc[i,"ltp"]=resdf.iloc[0]['ltp']

#calculate PL for open Position with help of ltp

for i, row in dfcont.query("status=='Open'").iterrows():
    bqty = row['buy_qty']
    sqty = row['sell_qty']
    bval = row['buy_value']
    sval = row['sell_value']
    ltp = row['ltp']
    status = row['status']

    if status == 'Open':
        if bqty > sqty:
            #print("buy side open")
            qty_2_sel = bqty - sqty
            ltp_value = qty_2_sel * ltp
            ltp_value = sval + ltp_value
            dfcont.loc[i, 'sell_value'] = ltp_value
            dfcont.loc[i, 'pl'] = ltp_value - bval
        else:
            #print("sell side open")
            qty_2_buy = sqty - bqty
            ltp_value = qty_2_buy * ltp
            ltp_value = bval + ltp_value
            dfcont.loc[i, 'buy_value'] = ltp_value
            dfcont.loc[i, 'pl'] = sval-ltp_value 
#Creating Strategy DataFrame            


# ensure datetime
dfcont['tdate'] = pd.to_datetime(dfcont['tdate'], format='%d-%b-%y')

dfstrg = (
    dfcont.assign(
        booked_pl = np.where(dfcont["net_qty"] == 0, dfcont["pl"], 0),
        unrel_pl  = np.where(dfcont["net_qty"] != 0, dfcont["pl"], 0),
        is_open   = dfcont["net_qty"] != 0,
        is_closed = dfcont["net_qty"] == 0
    )
    .groupby("tcode")
    .agg(
        no_of_cont=("cont", "count"),
        open_count=("is_open", "sum"),
        close_count=("is_closed", "sum"),
        booked_pl=("booked_pl", "sum"),
        unrel_pl=("unrel_pl", "sum"),
        opendt=("tdate", "min"),
        closedt=("tdate", "max"),
    )
    .reset_index()
)

# optional formatting
dfstrg["opendt"]  = dfstrg["opendt"].dt.strftime('%d-%b-%y')
dfstrg["closedt"] = dfstrg["closedt"].dt.strftime('%d-%b-%y')

dfstrg_more=df.gropuby("tcode").agg


dfstrg["total_pl"] = dfstrg["booked_pl"] + dfstrg["unrel_pl"]
dfstrg["status"] = np.where(dfstrg['open_count']>0,'Open','Closed')


def WriteAnalysisFile(stat):
    tcode_list=dfstrg.query(f"status=='{stat}'")['tcode'].to_list()
    #print(tcode_list)
    op_file=f"{base_dir}\{stat} Position Analysis.txt"
    cont_to_print=dfcont[dfcont['tcode'].isin(tcode_list)]
    f=open(op_file,"w")
    f.writelines(f"Trade Analysis as on  {datetime.now()}")
    f.write("\n")
    f.writelines("Summary of Open Positions")
    f.write("\n")
    f.writelines("-" * 80)
    f.write("\n")
    f.writelines(dfstrg.query(f"status=='{stat}'").to_string())
    f.write("\n")
    f.writelines("-" * 80)
    f.write("\n")
    f.writelines("Details of Open Positions")
    f.write("\n")
    f.writelines(cont_to_print.to_string())
    f.write("\n")
    f.writelines("-" * 80)
    f.write("\n")
    f.write("end of Report..........")
    f.write("\n")
    f.write("-" * 80)
    f.close()
    print(f"{stat} Analysis File Created for Review '{op_file}'") 

#cont_to_print="nifty-02Mar26-02"
#print(dfstrg.to_string())
#print(dfstrg.query(f'tcode=="{cont_to_print}"'))
#print(dfcont.query(f'tcode=="{cont_to_print}"'))
#print(df.query(f'tcode=="{cont_to_print}"').groupby(['cont','act'])[['qty','value']].sum().to_string())


WriteAnalysisFile('Open')
WriteAnalysisFile('Closed')