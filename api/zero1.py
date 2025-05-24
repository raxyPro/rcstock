import config_rc as conf


import logging
logging.basicConfig(level=logging.DEBUG)
from kiteconnect import KiteTicker
from kiteconnect import KiteConnect
api_key = "ntjirikhzleu7v2u"
api_secret = "j7qxsxv8hd5p9zerqfpagivztmvazcxh"


def readKey():
        fp=conf.daily_token_file
        f=open(fp,"r")
        return f.read()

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
    kite=KiteConnect(api_key=api_key)
    d = kite.generate_session("BJHtROjuwPMkamG5Ef4V0eomHQhkzgIt", api_secret=api_secret)
    print(d)
    act=d['access_token']
    print(act)
    kite.set_access_token(act)
    #print(kite.holdings())
    #print(kite.positions())

    ''' - get and save instrument to file
    list1  = kite.instruments()
    print(type(list1))

    f=open('f1.txt','w')
    for ele in list1:
    f.write(str(ele)+'\n')
    f.close()
    print("list writing complete")
    '''

def getQuote():
    kite=KiteConnect(api_key=api_key)
    act="9vYrYtaFH5Xza54iMP9Wj1DU4J4M63ZX"

    act=readKey()
    kite.set_access_token(act)
    s = []
    s.append("NFO:RELIANCE20AUG1800PE")
    s.append("NSE:RELIANCE")
    #s.append("NSE:COALINDIA")
    #s.append("NSE:BHARTIARTL")
    #s.append("NSE:MARUTI")
    #s.append("NSE:BANKNIFTY")
    print(kite.ltp(s))
    print(kite.quote(s))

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
    getQuote()