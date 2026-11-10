from datetime import datetime
import pystock_conf as pConf

class raxStockParam:
    # class variables defined in init method
    wd = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri']

    def __init__(self):
        tm = datetime.now()
        # tm = datetime(2020,12,8,19,00)
        self.tm = tm
        self.hh = int(tm.strftime("%H"))
        self.mm = int(tm.strftime("%M"))
        self.d3 = tm.strftime("%a")
        if self.d3 in self.wd:
            self.WeekDay = True
        else:
            self.WeekDay = False
        # print(self.d3)
        # h_add=timedelta(hours=9,minutes=30)
        # self.tm=tm-h_add
        # pass

    def LastTradeDay(self):  #
        # tm = datetime.now()
        tm = self.tm
        if (self.mm == 0):
            return True;
        if (int(self.mm) % min == 0):
            return True
        else:
            return False

    def NseOpen(self):
        d3 = self.d3
        hh = self.hh
        wd = self.wd
        if d3 in wd and hh <= 16:
            #print("Market Open")
            return "Open"
        else:
            #print("Market Closed")
            return "Close"
        # if ((d3!="Sat" and d3!="Sun") and (hh == 16 or hh==17 or hh==21)):


class raxJobTime:
    # class variables defined in init method
    wd = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri']

    def __init__(self):
        tm = datetime.now()
        # tm = datetime(2020,12,8,19,00)
        self.tm = tm
        self.hh = int(tm.strftime("%H"))
        self.mm = int(tm.strftime("%M"))
        self.d3 = tm.strftime("%a")
        if self.d3 in self.wd:
            self.WeekDay = True
        else:
            self.WeekDay = False
        # print(self.d3)
        # h_add=timedelta(hours=9,minutes=30)
        # self.tm=tm-h_add
        # pass

    def isMinute(self, min):  #
        # tm = datetime.now()
        tm = self.tm
        if (self.mm == 0):
            return True;
        if (int(self.mm) % min == 0):
            return True
        else:
            return False

    def NseOpen(self):
        d3 = self.d3
        hh = self.hh
        wd = self.wd
        if d3 in wd and hh <= 16:
            #print("Market Open")
            return "Open"
        else:
            #print("Market Closed")
            return "Close"
        # if ((d3!="Sat" and d3!="Sun") and (hh == 16 or hh==17 or hh==21)):


def getCashSymbols(stk):
    con = pConf.getMSCon()
    data1=[]
    if stk=='FO':
        res, data1 = pConf.getDataCon("select nsecode from tblstockmaster where fostock='Y'", con)
    if stk=="N50":
        res, data1 = pConf.getDataCon("select nsecode from tblstockmaster where nse50='Y'", con)
    if stk=="B30":
        res, data1 = pConf.getDataCon("select nsecode from tblstockmaster where bse30='Y'", con)
    slist = []
    #   print(data1)
    for d in data1:
        s = d['nsecode']
        dct = {}
        dct['sym'] = s
        dct['cont'] = "NSE:"+s
        slist.append(dct)
    # print(slist)
    return slist
def getKeyData(ky):
    con = pConf.getMSCon()
    res, data1 = pConf.getDataCon(f"select dt_val from tblkeydata where dt_key='{ky}'", con)

    return data1[0]['dt_val']
def getFOSymbol(stk,FO,expMonth):
    import json
    con = pConf.getMSCon()
    dt_val = getKeyData('fo_exp_dt')
    #print(dt_val)
    exp_dt = json.loads(dt_val)['curMonth']
    sym_cash = getCashSymbols(stk)
    #sym_cash.append('NIFTY')
    #sym_cash.append('BANKNIFTY')
    exp_dt=exp_dt.upper()
    e=exp_dt.split("-")
    e1 = f"{e[2]}{e[1]}"
    slist=[]
    for s in sym_cash:
        sym=s['sym']
        cnt="NFO:"+sym+e1+"FUT"
        dct = {}
        dct['sym'] = sym
        dct['cont'] = cnt
        slist.append(dct)


    return slist


if __name__=="__main__":
    getFOSymbol('Fut','CurMonth')
    #jt = raxJobTime()
    #getfoquotes('ohlc',True)
    #t=getopenpos()
    #print(t)
    #parse_chart_ink_alert("")
    #tbl=getcialert()
    #print(tbl)
    #ci_html()
    #d={}
    #d['market']=jt.NseOpen()
    #d['market1'] = jt.NseOpen()
    #print(d)