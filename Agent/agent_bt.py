#this i am building backtest for nifty straddle strategy

import datetime
import time
import math
import os
import pandas as pd
import agent_sql as aq
import agent_config as ac

class foBackTest():

    def __init__(self, bt_params):
        
        self.conn = aq.conn
        self.df=pd.DataFrame() #this will hold main data for backtest
        self.df_cash=pd.DataFrame() #this will hold cash data for backtest
        self.df_trade=pd.DataFrame() #this will hold trade for backtest
        self.bt_params=bt_params
        self.stock=self.bt_params["stock"]
        self.start_date=self.bt_params["date range"][0]
        self.end_date=self.bt_params["date range"][1]
        self.price_range=self.bt_params["price range"]
        self.lots=self.bt_params["lots"]
        self.stk_dis=self.getStkDistance(self.stock)
    def getStkDistance(self, sym): 
        if sym=="NIFTY":
            return 50
        if sym=="BANKNIFTY":
            return 100
        
    def getContractName(self,sym, dt,stk,opt):
        dt=dt.strftime("%d-%m-%y").upper()
        opt=opt.upper()
        stk=str(round(stk,2)).strip()
        return f"{sym}|{dt}|{opt}|{stk}"
    def logPrint(self, msg):
        #print(time.ctime(), msg)
        pass
    def getMainData(self):

        if 1:   
            self.logPrint("fetching data from tblfo")
            qry = "SELECT * from tblfo where sym=%s and dt between %s and %s and opn<>0 and cls<>0"
            df = pd.read_sql(qry,self.conn,params=(self.bt_params["stock"], self.start_date, self.end_date),)
            df.to_csv("nifty_data.csv", index=False)
            self.logPrint(f"data feteched and saved to nifty_data.csv {len(df)}")
            #print(df.head())
            self.logPrint("end time:")

        self.logPrint("start loading from CSV time:")
        df=pd.read_csv("nifty_data.csv")
        self.logPrint("Complete loading from CSV time")
        df['dt'] = pd.to_datetime(df['dt'])
        df['expdt'] = pd.to_datetime(df['expdt'])
        df['cont'] = df.apply(lambda x: self.getContractName(x['sym'], x['expdt'],x['stk'],x['opt']), axis=1)
        #print(df.head())
        self.logPrint("getting Cash Data from tblyahoo")
        qry_cash = "SELECT * FROM tblyahoo WHERE sym=%s"
        df_cash = pd.read_sql(qry_cash, self.conn, params=(self.stock,))
        df_cash['dt'] = pd.to_datetime(df_cash['dt'])
        self.logPrint("Cash data loaded: {}".format(df_cash.shape[0]))
        self.df=df
        self.df_cash=df_cash
        
        self.df_trade = self.df[['dt', 'sym']].drop_duplicates().copy()
        self.df_trade = self.df_trade.merge(self.df_cash[['dt', 'opn', 'cls']], on='dt', how='left').rename(columns={'opn': 'copn', 'cls': 'ccls'})
        #print(self.df_trade.head())
        

    def runTest(self):
        df=self.df
        dft = self.df_trade

        """
        loop for each day
        for each day
            identify cash level at open
            identify straddle strikes nearest call and put
            check in current week  options with cls between 40 and 50 
            validate if the identifed option strike is at least 250 point away from straddle strikes
            sell highest call and put options
            at day close buy back options sold
            calculate profit/loss
        """
        trade_row={}
        trade_list=[]
        trade_leg={'sym':'', 'act':'', 'cont':'', 'stk':0, 'qty':0, 'ent_pr':0, 'exit_pr':0, 'pl':0}

        dft['c_trd']=''
        dft['c_edt'] = pd.NaT
        dft['c_stk']=0.00
        dft['c_ent']=0.00
        dft['c_exit']=0.00
        dft['p_trd']=''
        dft['p_edt']=pd.NaT
        dft['p_stk']=0.00
        dft['p_ent']=0.00
        dft['p_exit']=0.00
        dft['c_pl']=0.00
        dft['p_pl']=0.00
        dft['pl']=0.00

        stk_d=self.stk_dis
        for idx,row in dft.iterrows():
            dt=row['dt']
            #print(row)
            copn=row['copn']
            ccls=row['ccls']
            c_stk = (copn // stk_d) * stk_d
            rem1 = copn % stk_d
            if rem1 >= (stk_d / 2):
                c_stk += stk_d
            p_stk = c_stk - stk_d
            dif = copn - c_stk + stk_d
            #print(f"Date: {dt}, Cash Open: {copn}, Cash Close: {ccls},Call Strike: {c_stk}, Put Strike: {p_stk}")

            safe_stk_ce = c_stk + 250
            safe_stk_pe = p_stk - 250
            ent_rnage= self.price_range

            df_day_ce = df[(df['dt'] == dt) & (df['opt'] == 'CE') & (df['stk'] >= safe_stk_ce)].sort_values(by=['expdt', 'stk'])
            df_day_ce = df_day_ce[(df_day_ce['opn'] >= ent_rnage[0]) & (df_day_ce['opn'] <= ent_rnage[1])].head(1)
            qty=750
            if not df_day_ce.empty:
                cont=self.getContractName(df_day_ce.iloc[0]['sym'], df_day_ce.iloc[0]['expdt'],df_day_ce.iloc[0]['stk'],df_day_ce.iloc[0]['opt'])
                edt = df_day_ce.iloc[0]['expdt']
                stk = df_day_ce.iloc[0]['stk']
                ent_at = df_day_ce.iloc[0]['opn']
                exit_at = df_day_ce.iloc[0]['cls']
                pl_ = ent_at - exit_at
                trade_desc=f"Sell {cont} at {ent_at} buy at {exit_at} PL: {pl_*qty}"
                dft['c_trd'].at[idx]="Sell Call"
                dft['c_edt'].at[idx]=edt
                dft['c_stk'].at[idx]=stk
                dft['c_ent'].at[idx]=ent_at
                dft['c_exit'].at[idx]=exit_at
                dft['c_pl'].at[idx]=pl_*qty
                #print(trade_desc)
            df_day_pe = df[(df['dt'] == dt) & (df['opt'] == 'PE') & (df['stk'] <= safe_stk_pe)].sort_values(by=['expdt', 'stk'], ascending=[True, False])
            df_day_pe = df_day_pe[(df_day_pe['opn'] >= ent_rnage[0]) & (df_day_pe['opn'] <= ent_rnage[1])].head(1)
            if not df_day_pe.empty:
                cont=self.getContractName(df_day_pe.iloc[0]['sym'], df_day_pe.iloc[0]['expdt'],df_day_pe.iloc[0]['stk'],df_day_pe.iloc[0]['opt'])
                edt = df_day_pe.iloc[0]['expdt']
                stk = df_day_pe.iloc[0]['stk']
                ent_at = df_day_pe.iloc[0]['opn']
                exit_at = df_day_pe.iloc[0]['cls']
                pl_ = ent_at - exit_at
                trade_desc=f"Sell {cont} at {ent_at} buy at {exit_at} PL: {pl_*qty}"
                dft['p_trd'].at[idx]="Sell Put"
                dft['p_edt'].at[idx]=edt
                dft['p_stk'].at[idx]=stk
                dft['p_ent'].at[idx]=ent_at
                dft['p_exit'].at[idx]=exit_at
                dft['p_pl'].at[idx]=pl_*qty
                #print(trade_desc)
            dft['pl'].at[idx]=dft['c_pl'].at[idx]+dft['p_pl'].at[idx]
            #dft.at[idx, 'pl_ce'] = df_day_ce.iloc[0]['lot_size'] * 10            
            #df_day_ce = df[(df['dt'] == dt) & (df['opt'] == 'CE')].sort_values(by=['sym','expdt','stk'])
            #df_day_pe = df[(df['dt'] == dt) & (df['opt'] == 'PE')].sort_values(by=['sym','expdt','stk'])
        

        #print(dft)
        total_pl=dft['pl'].sum()
        self.total_pl=total_pl
        #print("Total P/L for the period:", total_pl)
        
        dft.to_csv("nifty_straddle_trades.csv", index=False)   
        self.logPrint("Backtest completed and saved to nifty_straddle_trades.csv")

def runBT():
    conn = aq.conn
    start_month = datetime.datetime(2025, 8, 1)
    end_month = datetime.datetime(2025, 12, 31)
    
    current_month = start_month
    price_ranges = [(10, 20), (20, 30), (30, 40), (40, 50), (50, 60), (60, 70), (70, 80), (80, 90), (90, 100), (100, 110)]
    
    while current_month <= end_month:
        month_end = (current_month.replace(day=28) + datetime.timedelta(days=4)).replace(day=1) - datetime.timedelta(days=1)
        
        for price_range in price_ranges:
            bt_params = {
                "stock": "BANKNIFTY",
                "Strategy": "Sell Straddle",
                "date range": (current_month.strftime("%Y-%m-%d"), month_end.strftime("%Y-%m-%d")),
                "price range": price_range,
                "lots": 10,
                "ent_exit_rule": "intraday"
            }
            
            fo_bt = foBackTest(bt_params)
            fo_bt.getMainData()
            fo_bt.runTest()
            
            total_pl = fo_bt.total_pl
            back_test_name = f"nifty_straddle_bt_{bt_params['date range'][0]}_to_{bt_params['date range'][1]}_price_range_{price_range[0]}_{price_range[1]}"
            print(back_test_name, "Total P/L:", total_pl)
            # Support both mysql.connector connections and SQLAlchemy engines.
            if hasattr(conn, "cursor"):
                db_conn = conn
            elif hasattr(conn, "raw_connection"):
                db_conn = conn.raw_connection()
            else:
                raise AttributeError("Unsupported connection type for cursor access.")

            cursor = db_conn.cursor()
            insert_query = """
            INSERT INTO tblbt (backtest_name, start_date, end_date, price_range_low, price_range_high, profit)
            VALUES (%s, %s, %s, %s, %s, %s)
            """
            total_pl_val = float(total_pl) if total_pl is not None else None
            cursor.execute(
                insert_query,
                (
                    back_test_name,
                    bt_params['date range'][0],
                    bt_params['date range'][1],
                    price_range[0],
                    price_range[1],
                    total_pl_val,
                ),
            )
            #break  # Remove this break to run for all price ranges
        current_month = month_end + datetime.timedelta(days=1)
    db_conn.commit()
    cursor.close()
    if db_conn is not conn:
        db_conn.close()

if __name__ == "__main__":
    runBT()
