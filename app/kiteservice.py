import pystock_conf as pConf
import config_rc as conf
from kiteconnect import KiteConnect
import json
from datetime import datetime
import utilservice as utsrv

def readAccessCode():
    f = open(conf.access_code, "r")
    k = f.read()
    ka = k.split("_")
    k = ka[1]
    f.close
    return k


def setKite():
    api_key = "eoc1404nfih7u12l"
    api_secret = "hntrvwfsqcfmem7pm42zs1fhled6q8m3"
    kite = KiteConnect(api_key=api_key)
    access_token = readAccessCode()
    # access_token="B8NDDIREhJ8W6cDkt7m8jGpTC2B6B1iG"
    kite.set_access_token(access_token)
    return kite

def getKiteQuote(symlist):
    kite = setKite()
    quotes = kite.quote(symlist)  # last quote of stock
    return quotes

def getKiteQuoteLtp(sym): # return ltp for list of symbol
    kite = setKite()
    quotes = kite.ltp(sym)
    return quotes


def getonequote(sym):
    kite = setKite()
    quotes = kite.quote(sym)
    dt=quotes[sym]['last_trade_time']
    ltp =  quotes[sym]['last_price']
    ret_str = f"{dt} {ltp}"
    return ret_str

def getltp(kite,sym):
    quotes = kite.ltp(sym)
    return quotes

def getHistData(okite,sym,fdt,tdt,intv,cont,oi):
    d = okite.ltp(sym)
    inst = d[sym]['instrument_token']
    dl = okite.historical_data(inst, fdt, tdt, intv, continuous=False, oi=False)
    return dl

def save_ci_level(id,val):
    if val=='':
        val=0
    sql = f"update tblchartink set trade_sr = {val} where id={id}"

    pConf.exeSQL(sql)


def getcialert():
    #update_ci()
    tbl=ci_html()
    return tbl

def update_ci():
    """
    import requests
    url="https://rcpro.in/api/data.txt"
    x = requests.get(url)
    data_str = x.text
    #print(x.status_code)
    #print(x.text)
    """
    f = open("api.txt", "r")
    data_str = f.read()

    ar=data_str.split("\n")
    for i in range(0 , len(ar)):
        s = ar[i]
        if s.startswith("{"):
            try:
                parse_chart_ink_alert(s)
            except Exception as e:
                pass

def parse_chart_ink_alert(astr):
    #astr="""
    #{"stocks":"HAL,INDUSINDBK","trigger_prices":"1389.05,1182.5","triggered_at":"2:15 pm","scan_name":"Bollinger band + RSI Hour For BTST Buy","scan_url":"bollinger-band-rsi-hour-for-btst-buy","alert_name":"Alert for Bollinger band + RSI Hour For BTST Buy","webhook_url":"https:\/\/rcpro.in\/api\/chartink.php"}
    #"""
    #print(a)
    res = json.loads(astr)
    sn = res['scan_name']
    nc = res['stocks']
    nc1 = nc.split(",")
    ap = res['trigger_prices']
    ap1 = ap.split(",")
    dt = datetime.now().strftime("%Y-%m-%d")
    tm = res['triggered_at']
    #print(tm)
    """
    if "am" in tm:
        tm = tm.replace("am", "")
    if "pm" in tm:
        tm = tm.replace("pm","")
        tm1 = tm.split(":")
        tm1[0] = int(tm1[0]) + 12
        tm = f"{tm1[0]}:{tm1[1]}"
    """
    con=pConf.getMSCon()
    for i in range(0 , len(nc1)):
        #print(nc1[i],ap1[i])
        sym = nc1[i]
        tp= ap1[i]
        sql = "insert into tblchartink (alert_name,nsecode,alert_price,alert_date,alert_time) values "
        sql = sql + f"('{sn}','{sym}',{tp},'{dt}','{tm}')"
        try:
            pConf.exeSQLCon(sql,con)
        except Exception as e:
            pass
    """
    sql = "SELECT * from tblchartink"
    res, data1 = pConf.getData(sql)
    print (data1)
    """

def ci_html():
    sql = "delete  FROM `tblchartink` where alert_name like '15 Minutes Marubozu%' or alert_name like 'Bollinger band + RSI Hour For BTST%'"
    pConf.exeSQL(sql)

    a_n='IntraDay - RSI Cross < 20 - Hourly'
    a_n='IntraDay - RSI Cross > 80 on hourly Chart'
    a_n=''

    sql = "select ci.id as c_id,alert_name,ci.nsecode,sm.stname,alert_price,alert_date,alert_time,trade_sr from tblchartink ci inner join tblstockmaster sm on ci.nsecode=sm.nsecode  and ci.flag<>'N'"
    if a_n != '':
        sql = sql + f" where alert_name='{a_n}' "
    sql = sql + " order by ci.id desc"


    res, data1 = pConf.getData(sql)
    tbl = "<table border=1>"
    tbl = tbl + "<thead><tr><th>Scan Name</th><th>Stock Code</th><th>Stock Name</th><th>Price</th><th>Date</th><th>Time</th><th></th></tr></thead>"
    tbl = tbl + "<tbody>"
    for d in data1:
        id = d['c_id']
        nc = d['nsecode']
        stn=d['stname'][0:10]
        sn = d['alert_name']
        ap = d['alert_price']
        dt = d['alert_date']
        tm = d['alert_time']
        tsr = d['trade_sr']
        if tsr==0:
            tsr="''"
        #print(tm)
        txtid='txt' + str(id).strip()
        spnid='spn' + str(id).strip()
        inp_level=f"<input id={txtid} type=textbox value={tsr} maxlength=4 size=4> <button onclick=save_level('{id}')>Save</button> <span id='{spnid}'><span>"
        tbl = tbl + f"<tr><td>{sn}</td><td>{nc}</td><td>{stn}</td><td>{ap}</td><td>{dt}</td><td>{tm}</td><td>{inp_level}</td></tr>"
    tbl = tbl + "</tbody>"
    tbl = tbl + "</table>"
    return tbl

#---fo**
def getfoquotes():
    jt = utsrv.raxJobTime()
    mkt=jt.NseOpen()
    if mkt=="Open":
        updatefoquotes()

    tbl_g1 = fo_html('FO','T20G')
    tbl_l1 = fo_html('FO','T20L')

    tbl_g2 = fo_html('n50','T20G')
    tbl_l2 = fo_html('n50','T20L')

    ret_data = {}
    ret_data['nse_open'] = mkt
    ret_data['fo_gainer'] = tbl_g1
    ret_data['fo_looser'] = tbl_l1
    ret_data['n50_gainer'] = tbl_g2
    ret_data['n50_looser'] = tbl_l2

    return ret_data

def updatefoquotes():
    con=pConf.getMSCon()
    symlist = utsrv.getfosymbols()
    quotes = getKiteQuote(symlist)  # last quote of stock
    #print(quotes)
    ret_q = {}
    for q in quotes:
        ns=q.replace("NSE:","")
        #print(ns)
        #print(quotes[q])
        dt = quotes[q]['last_trade_time']
        ltp=quotes[q]['last_price']
        o1=quotes[q]['ohlc']['open']
        h1=quotes[q]['ohlc']['high']
        l1=quotes[q]['ohlc']['low']
        c1=quotes[q]['ohlc']['close']
        gl = ((c1 - o1) / o1) * 100
        sw = 0
        if gl>0:
            sw = ((h1-o1)/o1) * 100
        if gl < 0:
            sw = ((l1 - o1) / o1) * 100
        #print(dt,ltp,o1,h1,l1,c1)
        sql = "select count(*) as count from stockdata where nsecode='" + ns + "'"
        res, data1 = pConf.getDataCon(sql,con)
        cnt = int(data1[0]['count'])
        if cnt==0:
            sql = f"insert into stockdata(nsecode) values('{ns}') "
            pConf.exeSQL(sql)
        sql = f"update stockdata set nsecode='{ns}',data_dt='{dt}',o_p={o1},o_h={h1},o_l={l1}, "
        sql = sql + f" o_c={c1},o_prev={ltp},gl={gl},sw={sw} where nsecode='{ns}'"
        pConf.exeSQLCon(sql,con)
    #print(quotes)
def fo_html(grp,rep):
    a_r = "style = 'text-align:right'"
    if grp=="FO":
        ind_fld="fostock"
    if grp=="n50":
        ind_fld = "nse50"
    qry = f"SELECT sm.nsecode,sm.stname,sm.sec, sd.o_p,sd.o_h,sd.o_l,sd.o_c,sd.o_prev,sd.data_dt,sd.gl,sd.sw"
    qry = qry + f" FROM tblstockmaster sm INNER JOIN stockdata sd ON sm.nsecode = sd.nsecode and {ind_fld}='Y'"

    if rep=="T20G":
        qry = qry + " order by sw desc limit 20"
    if rep=="T20L":
        qry = qry + " order by sw  limit 20"
    #print(qry)
    res, data1 = pConf.getData(qry)
    tbl_sty="style=font-family:'Courier New'; font-size:8px'"
    tbl = f"<table {tbl_sty} border=1>"
    tbl = tbl + "<thead><tr><th>Sector</th><th>Code</th><th>Name</th><th>Ltp</th><th>Date</th><th>%GL</th><th>%SW</th><th>Remark</th></tr></thead>"
    tbl = tbl + "<tbody>"
    for d in data1:
        nc = d['nsecode']
        stn=d['stname'][0:5]
        sec = d['sec'][0:5]
        op = d['o_prev']
        o1 = d['o_p']
        h1 = d['o_h']
        l1 = d['o_l']
        c1 = d['o_c']
        dn = d['data_dt']
        if dn is not None:
            #dn = d['data_dt'].strftime("%d-%m %H:%M")
            dn = d['data_dt'].strftime("%H:%M")
        gl = d['gl']
        sw = d['sw']
        ohlc_remark=""
        if o1==l1 :
            ohlc_remark = "Op=Lo"
        if o1 == h1:
            ohlc_remark = "Op=Hi"
        tbl = tbl + f"<tr><td>{sec}</td><td>{nc}</td><td>{stn}</td>"
        tbl = tbl + f"<td {a_r}>{op}</td><td>{dn}</td><td {a_r}>{gl}</td><td {a_r}>{sw}</td><td>{ohlc_remark}</td></tr>"
    tbl = tbl + "</tbody>"
    tbl = tbl + "</table>"
    return tbl

# def fo_html_old():
#
#     qry = "SELECT sm.nsecode,sm.stname,sm.sec, sd.o_p,sd.o_h,sd.o_l,sd.o_c,sd.o_prev,sd.data_dt,sd.gl"
#     qry = qry + " FROM tblstockmaster sm"
#     qry = qry + " INNER JOIN stockdata sd"
#     qry = qry + " ON sm.nsecode = sd.nsecode and sm.fostock='Y' order by gl desc"
#     print(qry)
#     res, data1 = pConf.getData(qry)
#     tbl = "<table border=1>"
#     tbl = tbl + "<thead><tr><th>Sector</th><th>Code</th><th>Name</th><th>Open</th><th>High</th>"
#     tbl = tbl + "<th>Low</th><th>Close</th><th>Ltp</th><th>Date</th><th>%GL</th><th>ohlc Remark</th></tr></thead>"
#     tbl = tbl + "<tbody>"
#     for d in data1:
#         nc = d['nsecode']
#         stn=d['stname'][0:20]
#         sec = d['sec']
#         o1 = d['o_p']
#         h1 = d['o_h']
#         l1 = d['o_l']
#         c1 = d['o_c']
#         op = d['o_prev']
#         dn = d['data_dt']
#         if dn is not None:
#             dn = d['cdate'].strftime("%d-%b %H:%M")
#
#         gl = d['gl']
#         ohlc_remark=""
#         if o1==l1 :
#             ohlc_remark = "Open=Low"
#         if o1 == h1:
#             ohlc_remark = "Open=High"
#         tbl = tbl + f"<tr><td>{sec}</td><td>{nc}</td><td>{stn}</td><td>{o1}</td><td>{h1}</td><td>{l1}</td>"
#         tbl = tbl + f"<td>{c1}</td><td>{op}</td><td>{dn}</td><td style = 'text-align:right'>{gl}</td><td>{ohlc_remark}</td></tr>"
#     tbl = tbl + "</tbody>"
#     tbl = tbl + "</table>"
#     return tbl


def open_pos_html(ct,st):
    a_r="style = 'text-align:right'"
    dt = datetime.now().strftime("%Y-%m-%d")

    if ct=="Intraday":
        date_fld="datestart"
        if st=="Close":
            date_fld="dateclose"
        sql = f"select * from tbltradepos where  status='{st}' and {date_fld}='{dt}' order by  id desc"
    else:
        sql=f"select * from tbltradepos where  status='{st}' and catg='{ct}' and datestart<>'{dt}' order by  tradekey,sno"
    print(sql)
    res, data1 = pConf.getData(sql)
    tbl = "<table border=1  class='" + "" + "'>"
    tbl = tbl + "<thead><tr><th>sno</th><th>zdcont</th><th>pos</th><th>qty</th>"
    tbl = tbl + "<th>bprice</th><th>cprice</th><th>Date</th><th>cur Date</th><th>catg</th><th>pl</th><th>ac</th><th>recby</th><th>Auto Remark</th></tr></thead>"
    pl_tot = 0.00
    style_pl = ""

    for d in data1:
        a_remk = ""
        id1 = d['id']
        tkey = d['tradekey']
        sno=d['sno']
        z = d['zd_cont']
        p = d['pos']
        q = d['qty']
        bp = d['bprice']
        cp = d['cprice']
        ds = d['datestart'].strftime("%d-%b")

        dn = d['cdate']
        if dn is not None:
            dn = d['cdate'].strftime("%d-%b %H:%M")

        ct = d['catg']
        pl1=d['pl'] #for total
        rm = d['remk']
        pl = "{:,.2f}".format(d['pl'])

        if "BTST" in rm:
            a_remk = a_remk + "<span style='color:blue'>BTST<span>"

        if pl1 < 0:
            pl = "<span style='color:red'>" + "{:,.2f}".format(d['pl']) + "</span>"
        if pl1 > 0:
            pl = "<span style='color:green'>" + "{:,.2f}".format(d['pl']) + "</span>"

        ac = d['ac']
        rb = d['recby']
        tbl = tbl + f"<tr><td>{sno}</td><td>{z}</td><td>{p}</td><td>{q}</td><td>{bp}</td>"
        tbl = tbl + f"<td>{cp}</td><td>{ds}</td><td>{dn}</td><td>{ct}</td><td {a_r}>{pl}</td><td>{ac}</td><td>{rb}</td><td>{a_remk}</td></tr>"
        pl_tot = pl_tot + float(pl1)

    pl_tot_p = "{:,.2f}".format(pl_tot)
    if pl_tot < 0:
        pl_tot_p = "<span style='color:red'>" + "{:,.2f}".format(pl_tot) + "</span>"
    if pl_tot > 0:
        pl_tot_p = "<span style='color:green'>" + "{:,.2f}".format(pl_tot) + "</span>"
    tbl = tbl + f"<tr><td colspan=9>Total</td><td {a_r}>{pl_tot_p}</td></tr>"
    tbl = tbl + "</table>"


    return tbl

def open_pos_sum_html(ct):
    sql = f"select tradekey,sum(pl) as pl from tbltradepos where status='Open' and catg='{ct}' GROUP by tradekey order by tradekey"
    res, data1 = pConf.getData(sql)
    tbl = "<table border=1  class='" + "" + "'>"
    tbl = tbl + "<thead><tr><th>tradekey</th><th>pl</th></tr></thead>"
    tbl = tbl + "<tbody>"
    for d in data1:
        tkey = d['tradekey']
        pl = "{:,.2f}".format(d['pl'])
        tbl = tbl + f"<tr><td>{tkey}</td><td style = 'text-align:right'>{pl}</td></tr>"
    tbl = tbl + "</tbody>"
    tbl = tbl + "</table>"
    return tbl

def getopenpos():
    #update latest open position quotes
    con=pConf.getMSCon()
    sql = f"SELECT id,nsecode,zd_cont from tbltradepos where status='Open'"
    res, data1 = pConf.getDataCon(sql,con)
    symlist = []
    idlist = []
    kite = setKite()
    for r in data1:
        i1 = r['id']
        nc = r['nsecode']
        ns = r['zd_cont']
        # print(ns)
        symlist.append(ns)
        idlist.append(i1)
    quotes = kite.quote(symlist)
    for ns in symlist:
        if ns in quotes:
            d = quotes[ns]
            dt = d['last_trade_time']
            ltp = d['last_price']
            # ltp=d['ohlc']['close']
            # print(s,dt,ltp)
            q = f"update tbltradepos set cprice={ltp},cdate='{dt}' where zd_cont='{ns}' and status='Open'"
            pConf.exeSQLCon(q,con)
            q = f"update tbltradepos set pl = qty * (cprice-bprice) where zd_cont='{ns}' and status='Open'"
            pConf.exeSQLCon(q,con)
        else:
            pass
            #to update the table with some information
            #print("Data Not Found for ", ns)
    #id,tradekey,sno,zd_cont,pos,qty,bprice,cprice,status,datestart,catg,cdate,pl, ac,recby
    #Show Summary


    #tbl_sum_o=open_pos_sum_html('Option')
    #tbl_sum_c=open_pos_sum_html('Cash')

    tbl_det_intd= open_pos_html('Intraday','Open')
    tbl_det_intd_close = open_pos_html('Intraday','Close')
    tbl_det_opt = open_pos_html('Option','Open')
    tbl_det_cash = open_pos_html('Cash','Open')

    ret_h= tbl_det_intd + "<br>" + tbl_det_intd_close + "<br>" + tbl_det_opt + "<br>" + tbl_det_cash

    return ret_h

def test():
        sql = "select * from tbltradepos order by id desc LIMIT 30"

        res, data1 = pConf.getData(sql)
        for d in data1:
            dn = d['cdate'] #.strftime("%d-%b %H:%M")
            if dn is not None:
                print(dn)

if __name__=="__main__":
    t=getfoquotes()
    print(t)
    #parse_chart_ink_alert("")
    #tbl=getcialert()
    #print(tbl)
    #ci_html()
    #d=getfoquotes()
    #print(d)
    #c = open_pos_html('Intraday', 'Close')
    #print(c)