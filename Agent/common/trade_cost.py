"""ICICIdirect F&O trade cost (STT, txn, stamp, SEBI, brokerage, GST). Moved from agent_tools.py."""

def calculate_ic_fo_trade_cost(row):
    cont = str(row['cont'])
    act = str(row['act']).strip().lower()
    qty = float(row['qty'])
    entp = float(row['entp'])

    cont_l = cont.lower()

    # value / premium turnover
    value = qty * entp

    # exchange detection
    is_bse = "bsesen" in cont_l and "nse" not in cont_l
    is_nse = not is_bse

    # lot size
    if "nifty" in cont_l:
        lot1 = 65
    elif "cnxban" in cont_l:
        lot1 = 30
    elif "hdfban" in cont_l:
        lot1 = 550
    elif "bsesen" in cont_l:
        lot1 = 20
    elif "orafin" in cont_l:
        lot1 = 75
    elif "dixtec" in cont_l:
        lot1 = 50
    elif "raivik" in cont_l:
        lot1 = 1525

    lots = qty / lot1

    # N: brokerage
    brokerage = lots * 9.0

    # J: STT
    stt = 0.0
    if act == "sell":
        if is_nse:
            # options sell premium STT from 1-Apr-2026
            stt = value * 0.0015      # 0.15%
        else:
            # keep same unless you have a broker-specific BSE rule
            stt = value * 0.0015

    # K: transaction charges
    if is_nse:
        # NSE equity options = Rs 3553 per crore premium from 1-Mar-2026
        txn = value * (3553 / 10000000.0)   # 0.0003553
    else:
        # keep your earlier BSE assumption unless you have exact broker note
        txn = value * 0.000325

    # L: stamp duty (buy only)
    stamp = 0.0
    if act == "buy":
        stamp = value * 0.00003      # 0.003%

    # M: SEBI turnover charges
    sebi = value * 0.000001          # Rs 10 per crore

    # O: GST
    # Your contract note matches GST on brokerage + txn + sebi
    gst = 0.18 * (brokerage + txn + sebi)

    # P: total
    total = stt + txn + stamp + sebi + brokerage + gst

    retd= {
        "stt": round(stt, 2),
        "txn": round(txn, 2),
        "stamp": round(stamp, 2),
        "sebi": round(sebi, 2),
        "brokerage": round(brokerage, 2),
        "gst": round(gst, 2),
        "total": round(total, 2),
    }
    #if "bsesen" in cont_l:
        #print( qty , entp,value,is_bse,is_nse,cont,retd)
    return total
