from nsepy import get_history #https://nsepy.xyz/
from datetime import date
from datetime import datetime
from datetime import timedelta
from dateutil import parser


def getLastQuoteCash(sym):
    cur_dt = date.today()
    cur_dt_30 = cur_dt - timedelta(days=30)

    y = cur_dt.year
    m = cur_dt.month
    d = cur_dt.day

    y1 = cur_dt_30.year
    m1 = cur_dt_30.month
    d1 = cur_dt_30.day

    data = get_history(symbol=f"{sym}", start=date(y1, m1, d1), end=date(y, m, d))
    data[-1:]
    t_r = data.shape[0]
    # print(t_r)
    if t_r > 0:
        o = data[-1:]['Open']
        h = data[-1:]['High']
        l = data[-1:]['Low']
        c = data[-1:]['Close']
        p = data[-1:]['Last']
        dt = data[-1:].index
        return p[0], dt[0]
    else:
        return 0, date(1900, 1, 1)

def getLastQuoteFO(fo,sym,expdt,stk=0,typ=''):
    sym = sym.lower()
    cur_dt = date.today()
    cur_dt_30 = cur_dt - timedelta(days=30)

    y = cur_dt.year
    m = cur_dt.month
    d = cur_dt.day

    y1 = cur_dt_30.year
    m1 = cur_dt_30.month
    d1 = cur_dt_30.day
    #print(datetime.strptime(expdt,"%Y-%m-%d"))
    try:
        edt = parser.parse(expdt)
    except Exception as e:
        edt = expdt

    ey = edt.year
    em = edt.month
    ed = edt.day
    is_index = False
    if sym == "nifty" or sym == "banknifty":
        is_index=True
    #print(sym,expdt,ey,em,ed)
    if fo=='F':
        data = get_history(symbol=f"{sym}",
                                start=date(y1, m1, d1),
                                end=date(y, m, d),
                                futures=True,
                                index = is_index,
                                expiry_date=date(ey, em, ed))
    if fo=='O':
        stk = float(stk)
        #print(sym,expdt,stk,typ)
        data = get_history(symbol=f"{sym}",
                           start=date(y1, m1, d1),
                           end=date(y, m, d),
                           option_type=f"{typ}",
                           strike_price=stk,
                           index=is_index,
                           expiry_date=date(ey, em, ed))

    data[-1:]
    t_r = data.shape[0]
    # print(t_r)
    if t_r > 0:
        o = data[-1:]['Open']
        h = data[-1:]['High']
        l = data[-1:]['Low']
        c = data[-1:]['Close']
        p = data[-1:]['Last']
        dt = data[-1:].index
        return p[0], dt[0]
    else:
        return 0, date(1900, 1, 1)


if __name__ == "__main__":
    # p, dt = getLastQuoteCash('sbin')
    # print(p, dt)
    # p, dt = getLastQuoteFO('F','sbin', "2021-9-30")
    # print(p, dt)
    # p, dt = getLastQuoteFO('F','sbin', "2021-10-28")
    # print(p, dt)

     # p, dt = getLastQuoteFO('O','sbin',"2021-9-30",500,"CE")
     # print(p, dt)

    p, dt = getLastQuoteFO('O', 'nifty', "2021-9-30", 17000, "CE")
    print(p, dt)

    p, dt = getLastQuoteFO('O', 'nifty', "2021-9-9", 17000, "CE") #weekly expiry
    print(p, dt)
