import doTAService as TAS
from  datetime import datetime
import pandas as pd
from sqlalchemy import create_engine
sqlEngine = create_engine(f'mysql+pymysql://root:@127.0.0.1:3406/rcpro', pool_recycle=3600)
dbConnection = sqlEngine.connect()
print("Connection Successfull")

#try:
#    dbConnection.execute(f"DELETE FROM tblrec")
#except Exception as e:
#    pass

#print(ss)
st=datetime.now()
#df = pd.read_sql("select * from tblyahoo order by sym,data_dt", dbConnection)
#df.to_csv('fo.csv')
#df_a=pd.read_csv('fo.csv')
#df = df_a.query(f"sym=='TCS'")
#df = df.copy()
#df['test']="jo"
#print(df)
#df=df_a.query("sym=='TCS'")
#print(df)
en=datetime.now()
d = (en - st)
print(st,en,"Total Seconds" ,d.total_seconds())
#exit(1)
st=datetime.now()
print("Start",st)
#ss=['ASIANPAINT']

file = (r'C:\Users\Rampal\Dropbox\InvestingTrading\Parameter.xlsx')
# newData = pd.read_excel(file,sheet_name='Stocks',engine='openpyxl')
dfp = pd.DataFrame()
dfp = pd.read_excel(file, engine='openpyxl')
TAS.dfp=dfp
#df1 = dfp[dfp['Stock'] == 'MARUTI'].copy()
# if len(df1) == 0:
#     print("Support Resistance Data Not Available for ", x.sym)
# else:
#     ws = df1.loc[1].WS
#     wr = df1.loc[1].WR
#     print("Support Resistance Data", ws, wr)
l=[]
ss = TAS.getSymbol('n50')
#ss = TAS.getSymbol('fo')
#ss = ['RELIANCE','MARUTI','TCS']
dfa = pd.DataFrame()
i=0
for s in ss:
    #print(s)
    d=TAS.doTA(s,dbConnection)
    #print(d)
    if len(dfa)==0:
        print("Added")
        dfa = pd.DataFrame(d,index=[i])
        i = i +1
        #print(dfa)
        #exit(1)
    else:
        print("Appended")
        dfa=dfa.append(d,ignore_index=True)
        i = i + 1

    #exit(1)
    #pass
en=datetime.now()
d = (en - st)
print("End ",en,"Total Seconds" ,d.total_seconds())
#fo = pd.concat(l, axis=0, ignore_index=True)
#print(dfa)
dfa.index.name='Sno'
dfa.to_csv("ta_all.csv")
#print(l)
#sql = f"select * from tblrec order by sym"
#df = pd.read_sql(sql, dbConnection)
#df.reset_index(drop=True, inplace=True)
#print(df)


dbConnection.close()



