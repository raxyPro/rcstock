def getSingleDayCandle(o,h,l,c):
    try:
        ln = round(h - l, 2)
        # check if the doji is formed
        pre_ = ""
        d = o - c
        if d < -1:
            d = d * -1
        p = (d / o) * 100
        print(p)
        if p < .05:
            pre_ = "Doji"

        wx_u = wx_d = 0
        if c > o:
            wx_u = round((h - c), 2)
            wx_d = round((o - l), 2)
        if c < o:
            wx_u = round((h - o), 2)
            wx_d = round((c - l), 2)

        wx_d_p = (wx_d / ln) * 100
        wx_d_p = round(wx_d_p, 2)
        wx_u_p = (wx_u / ln) * 100
        wx_u_p = round(wx_u_p, 2)

        wx_remk = pre_
        if wx_u_p > 55:
            wx_remk += " Upper Wix"
        if wx_d_p > 55:
            wx_remk += " Lower Wix"
        return wx_remk + str(p)
    except Exception as e:
        return "Error in Candle"
    # print(o,h,l,c,ln,wx_u,wx_d,wx_d_p,wx_u_p)

    # return f"ln={ln} wx_down {wx_d} wx_up {wx_u} "
    # print(wx_remk)


def BuySell(x):
    s = x.sma_status
    dt = x.data_dt
    o = x.open
    c = x.close
    l = x.low
    s50 = x.sma50
    s20 = x.sma20
    cdl = x.Candle
    bs_remk = ""
    if s == "Bull" and (o < s50 and c > s20):
        bs_remk += " Super Candle Cross 20 and 50"
    else:
        if s == "Bull" and (o < s50 and c > s50):
            # print(s,o,c,s50)
            bs_remk += " Buy-50 SMA Cross"
        if s == "Bull" and (o < s20 and c > s20):
            # print(s,o,c,s50)
            bs_remk += " Buy-20 SMA Cross"
        if "Lower Wix" in cdl:
            d = l - s20
            p = (d / s20) * 100
            # print(dt,cdl,p)
            if p < 1.25:
                bs_remk += " 20 SMA Candle Support"
    return bs_remk


def SMAStatus(x):
    csma20 = x.sma20
    csma50 = x.sma50
    d = x.data_dt
    # print("SMA ",d,csma20,csma50)
    if csma20 > csma50:
        return "Bull"
    else:
        return "Bear"


def SMACross(x):
    # y=x.shift(2)
    # print(y.data_dt)
    # print(x.data_dt)
    # print(x.name)
    if x.name > 0:
        psma20 = df.at[x.name - 1, "sma20"]
        psma50 = df.at[x.name - 1, "sma50"]
        csma20 = x.sma20
        csma50 = x.sma50

        # print(p_dt, x.data_dt)

        if psma20 < psma50 and csma20 > csma50:
            return "Bullish Cross Over"
        if psma20 > psma50 and csma20 < csma50:
            return "Bearish Cross Over"


