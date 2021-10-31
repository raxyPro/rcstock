import config_rc as conf


import logging
logging.basicConfig(level=logging.DEBUG)
from kiteconnect import KiteTicker
from kiteconnect import KiteConnect
api_key = "ntjirikhzleu7v2u"
api_secret = "j7qxsxv8hd5p9zerqfpagivztmvazcxh"


def readKey():

    f=open(conf.request_token,"r")
    k=f.read()
    ka=k.split("_")
    k=ka[1]
    f.close
    return k

def readAccessCode():

    f=open(conf.access_code,"r")
    k=f.read()
    ka=k.split("_")
    k=ka[1]
    f.close
    return k

def getURL():

    kite=KiteConnect(api_key=api_key)
    #--------- steps to get access token
    print(kite.login_url())

def genSetSession():
    # Redirect the user to the login url obtained
    # from kite.login_url(), and receive the request_token
    # from the registered redirect url after the login flow.
    # Once you have the request_token, obtain the access_token
    # as follows.

    request_token=readKey()
    print(request_token)

    kite=KiteConnect(api_key=api_key)
    request_token="E2HtR1q2W3UC7ZyydQWspxXQ5YdYJUT0"
    d = kite.generate_session(request_token, api_secret=api_secret)
    print(d)
    act=d['access_token']
    print(act)
    kite.set_access_token(act)
    #Save the toke to file to be used by other Programs
    f = open(conf.access_code, "w")
    f.write(f"Token_{act}_")
    f.close
    #print(kite.holdings())
    #print(kite.positions())

def getInst():
    #''' - get and save instrument to file
    kite = KiteConnect(api_key=api_key)
    list1  = kite.instruments()
    print(type(list1))


    f=open('sym.txt','w')
    for ele in list1:
        f.write(str(ele)+'\n')
    f.close()

    print("list writing complete")


def getQuote():
    kite=KiteConnect(api_key=api_key)
    act=readAccessCode()
    #act = "7X1Q3l0fuC7FPhrOD1yqdp82mvug4sUC"
    kite.set_access_token(act)
    s = []
    #s.append("NFO:ACC20AUG1800PE")
    #s.append("NSE:RELIANCE")
    #s.append("NSE:ACC")

    #s.append("NFO:NIFTY01APR2114800CE")
    #s.append("NSE:COALINDIA")
    #s.append("NSE:BHARTIARTL")
    #s.append("NSE:MARUTI")
    #s.append("NSE:BANKNIFTY")

    #s.append("NSE:NIFTY 50") # working
    #s.append("NFO:NIFTY2140814900CE")


    s.append("NSE:ACC")
    s.append("BSE:VIRINCHI")
    s.append("BSE:TATASTLBSL")
    #s.append("NFO:NIFTY2140814700PE")

    print(kite.ltp(s))
    #print(kite.quote(s))

    """
    print(type(list1))
    i = 0
    for dict1 in list1:
    i = i + 1
    if i>10:
        break
    print(dict1)
    """
#print(__name__)
if __name__ == "__main__":
    #getURL()
    #genSetSession()
    #getQuote()
    getInst()