from itertools import permutations
def getGrade(r):
    return "A"


def calcSpread_step1(fo,sym, typ):

    # get the data frame for desired deal
    cols = ['symbol', 'typ', 'strike_pr', 'close', 'cash', 'lot', 'prem']
    # sym="RELIANCE"
    # typ='CE'
    fos = fo.query(f"symbol =='{sym}' and typ=='{typ}' and strike_pr>cash  ")[cols].copy()
    fos = fos.astype({"strike_pr": int})  # this is required otherwise it will generate too many combinations
    #
    #fos

    cash = fos['cash'].iloc[0]
    stk1 = fos['strike_pr'].iloc[0]
    stk2 = fos['strike_pr'].iloc[1]
    stk_c = stk2 - stk1
    import math

    # d1=float(cash) /float(stk_c) this does not work investigate

    u1 = math.ceil(cash / stk_c) * stk_c
    l1 = math.floor(cash / stk_c) * stk_c

    udiff = u1 - cash
    ldiff = cash - l1

    if udiff < ldiff:
        s_stk = u1
    else:
        s_stk = l1
    # print(sym,typ,cash,stk_c,u1,l1,udiff,ldiff,s_stk)
    print(sym, typ, cash, stk_c, s_stk)

    # slist=['RELIANCE','TCS','RELIANCE','TITAN']
    if typ == 'CE':
        s_stk1 = s_stk + (stk_c * 6)
        fo1 = fo.query(f"symbol =='{sym}' and typ=='{typ}' and strike_pr>={s_stk} and strike_pr<={s_stk1}  ")[
            cols].copy()
        fo1.sort_values("strike_pr", ascending=True)[cols]
    else:
        s_stk1 = s_stk - (stk_c * 6)
        fo1 = fo.query(f"symbol =='{sym}' and typ=='{typ}' and strike_pr<={s_stk} and strike_pr>={s_stk1}  ")[
            cols].copy()
        fo1.sort_values("strike_pr", ascending=False)[cols]

    fo1.style.format({"strike_pr": "{:,d}", "prem": "{:.2f}"})
    fo1['Grade'] = fo1.apply(getGrade)
    fo1.set_index('strike_pr', inplace=True)
    return fo1


def genTrade(sym, typ, p, p1):
    fo2 = fo1.loc[[p, p1]].copy()

    # print("Trade1\n",fo2)

    i1 = fo2.index[0]
    i2 = fo2.index[1]
    cash = fo2.loc[i1].cash

    stk1 = i1
    act1 = "Buy"
    typ1 = typ
    cmp1 = fo2.loc[i1].close
    stk2 = i2
    act2 = "Sell"
    typ2 = typ
    cmp2 = fo2.loc[i2].close
    if typ == 'CE':
        max_l = (cmp1 - cmp2).round(2)
        max_p = (((stk2 - stk1) + cmp2) - cmp1).round(2)
    else:
        max_l = (cmp1 - cmp2).round(2)
        max_p = (((stk1 - stk2) + cmp1) - cmp2).round(2)

    lot = fo2.loc[i1].lot

    max_l_amt = max_l * lot
    max_p_amt = max_p * lot
    rrr = max_p_amt / max_l_amt

    d = {}
    d['sym'] = sym
    d['cash'] = cash
    d['act1'] = act1
    d['stk1'] = stk1
    d['typ1'] = typ1
    d['cmp1'] = cmp1

    d['act2'] = act2
    d['stk2'] = stk2
    d['typ2'] = typ2
    d['cmp2'] = cmp2

    d['max_l'] = max_l_amt
    d['max_p'] = max_p_amt
    d['ratio'] = rrr.round(2)
    d['Grade'] = fo2.loc[i1].Grade

    return d


def calcSpread_step2(fo1, sym, typ):
    fo1
    s = fo1.index.tolist()
    s

    allp = permutations(s, 2)
    # print(list(allp))

    t_lst = []
    for p in list(allp):
        if typ == 'CE':
            if p[0] < p[1]:
                t_lst.append(genTrade(sym, typ, p[0], p[1]))
        else:
            if p[0] > p[1]:
                t_lst.append(genTrade(sym, typ, p[0], p[1]))

    dtrd = pd.DataFrame(t_lst)
    if typ == 'CE':
        dtrd.sort_values(by=["stk1", "stk2"], inplace=True)
    else:
        dtrd.sort_values(by=["stk1", "stk2"], ascending=[False, False], inplace=True)

    return dtrd