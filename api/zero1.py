import logging
logging.basicConfig(level=logging.DEBUG)
from kiteconnect import KiteTicker
from kiteconnect import KiteConnect
api_key = "ntjirikhzleu7v2u"
api_secret = "j7qxsxv8hd5p9zerqfpagivztmvazcxh"


kite=KiteConnect(api_key=api_key)

#--------- steps to get access token

print(kite.login_url())

# Redirect the user to the login url obtained
# from kite.login_url(), and receive the request_token
# from the registered redirect url after the login flow.
# Once you have the request_token, obtain the access_token
# as follows.

#d = kite.generate_session("QiMAh3CnXmmcIFCh1aqY6fBjS1doC2NT", api_secret=api_secret)
#print(d)
#act=d['access_token']

kite.set_access_token("z0gxN7qsY6Os3iiRttKCGOYlXEOzrl7T")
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