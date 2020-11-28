from nsetools import Nse
from datetime import datetime
def test():
    oNse = Nse()
    ns='MARUTI'
    print(ns)
    q = oNse.get_quote(ns)
    print(q)
    q_dict={}
    q_dict["pDate"]=q['secDate']
    q_dict["Open"]=q['open']
    q_dict["Low"]=q['dayLow']
    q_dict["High"]=q['dayHigh']
    q_dict["Close"]=q['closePrice']
    q_dict["PClose"]=q['lastPrice']
    q_dict["52-wk high"]=q['low52']
    print(q_dict)
    exit(1)      
    
if __name__ == "__main__":
    test()
    