import conf_nse as nc
import doPerfSQL as sq
import pandas as pd

def getData(conn,sql):
  
    cur = conn.cursor()
    cur.execute(sql)
    rows = cur.fetchall()

    for row in rows:
        print(row)

def nseCash(conn):
    print(sq.sql_bse_30)

    df = pd.read_sql_query(sq.sql_bse_30, conn)

    df['GainLoss'] = ((df['CLOSE'] - df['OPEN'])/df['OPEN']) * 100
    df1=df.sort_values(by=['GainLoss'], ascending=False)

    print("Top Nifty Gainer")
    print(df1.head(5))

    df2=df.sort_values(by=['GainLoss'], ascending=True)

    print("Top Nifty Looser")
    print(df2.head(5))
    
def nseFO(conn,sql):
    #print(sql)
    df = pd.read_sql_query(sql, conn)
    #df[OI_LOT]=df[OPEN_INT]/df[lot]
    #df1=df.sort_values(by=['PRM_Gain'],ascending=True)
    print("Top Premium Gainer")
    df.to_csv("fo.csv")
    print(df.head(10))
 
 