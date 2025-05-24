#Option Multiplier Trading System

from datetime import datetime
import pandas as pd
import pystock_conf as pConf
import time
from pandas._libs.tslibs.parsing import tzoffset

import utilservice as utsrv
import kiteservice as ks

def getStrikeStr(stk):
    stk_str = str(stk).replace(".00", "")
    stk_str = str(stk).replace(".0", "")
    # print(sym, cnt, ltp, opt_typ, stk)
    if "." in stk_str and stk_str[-1] == '0' :
        stk_str = stk_str[0:len(stk_str) - 1]
    return stk_str

def myround(x, prec=2, base=.05):
  return round(base * round(float(x)/base),prec)


class clsOMTrade:
    con=object()
    sym = ""
    expdt = ""
    eym= ""
    call_op= ""
    put_op = ""

    lst_dt=[]
    lst_dt_1 = []
    st_call = st_put = 0.00
    lot = stk_fact = 0
    trd_date = ''
    lstt=[]
    def __init__(self):
        self.con = pConf.getMSCon()
        #self.lst_dt=['2021-11-11','2021-11-10','2021-11-09']
        #self.lst_dt_1 = ['11-Nov-2021','10-Nov-2021','09-Nov-2021']

        #self.lst_dt=['2021-11-10','2021-11-09','2021-11-08']
        #self.lst_dt_1 = ['10-Nov-2021','09-Nov-2021','08-Nov-2021']

        #three days before the expiry will change to next Month#######
        self.exp_dt='25-Nov-2021'
        self.eym = '21NOV'
    def gethl(self):
        sql = f"select max(high) as max,min(low) as min from tblyahoo where typ='CashDay' and sym='{self.sym}' and (dt='{self.lst_dt[0]}' or dt='{self.lst_dt[1]}' or dt='{self.lst_dt[2]}') order by dt desc"
        #print(sql)
        res,data1=pConf.getDataCon(sql,self.con)
        #print(data1)
        hh=float(data1[0]['max'])
        ll = float(data1[0]['min'])
        print("3 Day HH", hh)
        print("3 Day LL", ll)
        #hh1 =hh * (1+.01)
        #ll1 = ll * (1 - .01)

        hh1 = myround(hh + (hh * .01))
        ll1 = myround(ll - (ll * .01))

        print("3 Day HH + 1%", hh1)
        print("3 Day LL - 1%", ll1)
        return hh,ll,hh1,ll1


    def getLot(self):
        sql = f"select nseCode,lot from tblstockmaster where nseCode='{self.sym}'"
        #print(sql)
        res,data1=pConf.getDataCon(sql,self.con)
        #print(data1)
        lot = data1[0]['lot']
        print("lot", lot)
        return lot


    def getStrikeFactor(self,hh1):
        # get strike factor
        sql = f"select symbol,strike_pr from tblnsefo where symbol='{self.sym}' and option_typ='CE' and expiry_dt='{self.exp_dt}' and strike_pr>'{hh1}' order by timestamp desc,strike_pr limit 2"
        #print(sql)
        res,data1=pConf.getDataCon(sql,self.con)
        stk1=data1[0]['strike_pr']
        stk2 = data1[1]['strike_pr']
        stk = stk2-stk1
        print("Strike Factor", stk)
        return stk


    def getStrikeCall(self,hh1):

        if self.st_call == 0:
            sql = f"select symbol,strike_pr,open_int from tblnsefo where symbol='{self.sym}' and option_typ='CE' and expiry_dt='{self.exp_dt}' and strike_pr>'{hh1}' order by timestamp desc,strike_pr limit 5"
            #print(sql)
            #print(data1)
            res,data1=pConf.getDataCon(sql,self.con)

            st_call=0
            for i in range(0,4):
                self.st_call=float(data1[i]['strike_pr'])
                oi=int(data1[i]['open_int'])
                oi_lot = oi/self.lot
                #print(st_call, oi_lot)
                if oi_lot>=70:
                    break
        else:
            self.call_op = "Yes"
        print("Call Strike", self.st_call)
        return self.st_call

    def getStrikePut(self,ll1):
        if self.st_put == 0:
            sql = f"select symbol,strike_pr,open_int from tblnsefo where symbol='{self.sym}' and option_typ='PE' and expiry_dt='{self.exp_dt}' and strike_pr<'{ll1}' order by timestamp desc,strike_pr desc limit 5"
            #print(sql)
            res,data1=pConf.getDataCon(sql,self.con)
            #print(data1)
            st_put = 0
            for i in range(0,4):
                self.st_put=float(data1[i]['strike_pr'])
                oi=int(data1[i]['open_int'])
                oi_lot = oi/self.lot
                #print(st,oi_lot)
                if oi_lot>=70:
                    break
        else:
            self.put_op = "Yes"

        print("Put Strike", self.st_put)
        return self.st_put

    def gethl_call(self,st_call):
        sql = f"select max(high) as max, min(low) as min from tblnsefo where symbol='{self.sym}' and option_typ='CE' and expiry_dt='{self.exp_dt}' and strike_pr='{st_call}' "
        sql = sql + f" and (timestamp ='{self.lst_dt_1[0]}' or timestamp ='{self.lst_dt_1[1]}' or timestamp='{self.lst_dt_1[2]}') order by timestamp"
        res,data1=pConf.getDataCon(sql,self.con)

        #print(sql)
        #print(data1)
        #exit(1)
        try:
            c_hh=float(data1[0]['max'])
            c_ll = float(data1[0]['min'])
        except Exception as e:
            c_hh=0
            c_ll= 0
        print("Call High",c_hh)
        print("Call Low", c_ll)
        return c_hh, c_ll

    def gethl_put(self,st_put):
        sql = f"select max(high) as max, min(low) as min from tblnsefo where symbol='{self.sym}' and option_typ='PE' and expiry_dt='{self.exp_dt}' and strike_pr='{st_put}' "
        sql = sql + f" and (timestamp ='{self.lst_dt_1[0]}' or timestamp ='{self.lst_dt_1[1]}' or timestamp='{self.lst_dt_1[2]}') order by timestamp"
        #print(sql)
        res,data1=pConf.getDataCon(sql,self.con)
        #print(data1)
        try:

            p_hh=float(data1[0]['max'])
            p_ll = float(data1[0]['min'])
        except Exception as e:
            p_hh=0
            p_ll= 0

        print("Put High",p_hh)
        print("Put Low", p_ll)
        return p_hh,p_ll
    #********************************************** Main Process

    def calcTrade(self):

        #calculate for ashimita patel trading system
        # step 1 get the three day data
        hh,ll,hh1,ll1 = self.gethl()
        # step 2 get the lot and strike factor
        self.lot = self.getLot()
        self.getStrikeFactor(hh1)
        st_call = self.getStrikeCall(hh1)
        st_put = self.getStrikePut(ll1)


        #gather 3 days data for call and put
        c_hh,c_ll = self.gethl_call (st_call)
        p_hh, p_ll = self.gethl_put(st_put)

        ent_call = myround(c_hh + (c_hh*.1))
        sl_e1 = myround(ent_call - (st_call * .02))
        sl_e2 = myround(c_ll - (c_ll * .15))
        sl_call = max(sl_e1,sl_e2)
        tget_call = ent_call + (st_call * .02)

        ent_put = myround(p_hh + (p_hh * .1))
        sl1 = myround(ent_put - (st_put * .02))
        sl2 = myround(p_ll - (p_ll * .15))
        sl_put = max(sl1,sl2)
        tget_put = ent_put + (st_put * .02)


        print("Call Entry, SL , Target",ent_call,sl_call,tget_call)
        print("Put Entry, SL, Target", ent_put, sl_put, tget_put)

        lstt=[]
        dtrd={}
        dtrd['dt'] = self.trd_date
        dtrd['sym']=self.sym
        dtrd['cont'] = "NFO:"+self.sym+self.eym+getStrikeStr(st_call)+"CE"
        dtrd['action'] = "Buy"
        dtrd['entry']  = ent_call
        dtrd['cap'] = ent_call * self.lot
        dtrd['lot'] = self.lot
        dtrd['target'] = tget_call
        dtrd['sl'] = sl_call
        dtrd['OpenPos'] = self.call_op
        #dtrd['remark'] = self.remark_call
        lstt.append(dtrd)
        dtrd={}
        dtrd['dt'] = self.trd_date
        dtrd['sym']=self.sym
        dtrd['cont'] = "NFO:"+self.sym+self.eym+getStrikeStr(st_put)+"PE"
        dtrd['action'] = "Buy"
        dtrd['entry']  = ent_put
        dtrd['cap'] = ent_put * self.lot
        dtrd['lot'] = self.lot
        dtrd['target'] = tget_put
        dtrd['sl'] = sl_put
        dtrd['OpenPos'] = self.put_op
        #dtrd['remark'] = self.remark_put
        lstt.append(dtrd)
        self.lstt = lstt

    def saveTrade(self):
        sql = ""
        #append record to database

def calOM():
    con=pConf.getMSCon()
    trade_date='22-Nov-21'
    lst_dt=['2021-11-18','2021-11-17','2021-11-16']
    lst_dt_1 = ['18-Nov-2021','17-Nov-2021','16-Nov-2021']
    # Checking data integrity

    check_for_data=True
    if check_for_data:
        for l in lst_dt:
            sql = f"select * from tblyahoo where dt='{l}'"
            res,data = pConf.getDataCon(sql,con)
            if data:
                print("Success - Cash Data for ", l)
            else:
                print("Fail - Cash Data for ", l)
                exit(1)

        for l in lst_dt_1:
            sql = f"select * from tblnsefo where timestamp='{l}'"
            res,data = pConf.getDataCon(sql,con)
            if data:
                print("Success - FO Data for ", l)
            else:
                print("Fail - Cash Data for ", l)
                exit(1)

    #exit(1)


    #CheckForData()

    cols = ['dt', 'sym', 'cont', 'action', 'entry', 'lot', 'cap', 'target', 'sl', 'OpenPos','remark']
    dft = pd.DataFrame(columns=cols)
    # print(dft)
    # exit(1)

    syms = ['ASHOKLEY', 'AUROPHARMA', 'DLF', 'HINDPETRO', 'JUBLFOOD', 'L&TFH', 'MINDTREE', 'RBLBANK', 'TATAMOTORS',
            'TECHM', 'TITAN', 'VOLTAS']
    # syms = ['ASHOKLEY', 'AUROPHARMA','DLF']
    # read XL and get the sym list
    f = r'C:\Users\Rampal\Dropbox\AppDev\Projects\rcpro.in\app\Option_Multiplier_DashBoard.xls'
    df = pd.read_excel(f, index_col=0)
    print(df.columns)

    syms = []

    for i in range(len(df)):
        rw = df.loc[df.index[i]]
        sym = rw.Scrip
        calc1 = rw.Calc1
        if calc1 == "Yes":
            syms.append(sym)

    #print(syms)
    # exit(1)

    #syms = ['DLF','ADANIENT']
    res,ops = pConf.getData("select nsecode,zd_cont,stk,typ from tbltradepos where status='Open' and recby='OM'")

    for sym in syms:
        print(sym)
        om = clsOMTrade()
        om.sym = sym
        om.trd_date = trade_date  #ensure to download data for other wise false trade will be generated
        om.lst_dt = lst_dt
        om.lst_dt_1 = lst_dt_1
        #check if a position already exists
        om.st_call=0
        om.st_put = 0
        for o1 in ops:
            print(o1)
            stk = o1['stk']
            typ = o1['typ']

            if o1['nsecode']==sym:
                #print("Open Position",sym,typ,stk)
                if typ=="CE":
                    om.st_call =float(stk)
                if typ=="PE":
                    om.st_put =float(stk)
                #exit(1)
        om.calcTrade()
        om.saveTrade()
        lstt = om.lstt
        dft = dft.append(lstt)
    # df.index = range(1, len(df)+1, 1)
    #print(dft)

    #print(dft)
    dft.index.name = "sno"
    dft.reset_index(inplace=True)
    dft.drop(columns=['sno'], inplace=True)
    dft.index.name = "sno"

    #print(dft.columns)
    #dft['sno'] = range(1, len(dft) + 1)
    #print(dft.index.name)

    #print(dft)
    dft.to_excel('om_order.xlsx')

if __name__=="__main__":
    calOM()