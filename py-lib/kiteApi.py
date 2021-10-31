import config_rc as conf

import logging
logging.basicConfig(level=logging.DEBUG)

from kiteconnect import KiteTicker
from kiteconnect import KiteConnect
api_key = "ntjirikhzleu7v2u"
api_secret = "j7qxsxv8hd5p9zerqfpagivztmvazcxh"

class KiteApi():
    token_file=conf.access_code
    def readAccessCode(self):
        f=open(conf.access_code,"r")
        k=f.read()
        ka=k.split("_")
        k=ka[1]
        f.close
        return k

    def getURL(self):

        kite=KiteConnect(api_key=api_key)
        #--------- steps to get access token
        print(kite.login_url())

    def genSession(self,rt):
        try:
            # Redirect the user to the login url obtained
            # from kite.login_url(), and receive the request_token
            # from the registered redirect url after the login flow.
            # Once you have the request_token, obtain the access_token
            # as follows.
            kite=KiteConnect(api_key=api_key)
            d = kite.generate_session(rt, api_secret=api_secret)
            print(d)
            act=d['access_token']
            print(act)
            kite.set_access_token(act)
            print(conf.access_code)
            f = open(conf.access_code,"w")

            f.write(f"Token_{act}_")
            f.close
            return True,act
        except Exception as e:
            return False, str(e)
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

    def getTestQuote(self):
        r={}
        
        k ="NSE:RELIANCE" 
        r["inst"]=k
        
        r["key"]=conf.access_code
        s = []
        s.append("NSE:RELIANCE")
        try:
            kite=KiteConnect(api_key=api_key)
            act=self.readAccessCode()
            r["key"]=act
            print("act",act)
            kite.set_access_token(act)
            
            #s.append("NFO:RELIANCE20AUG1800PE")
            
            #s.append("NSE:COALINDIA")
            #s.append("NSE:BHARTIARTL")
            #s.append("NSE:MARUTI")
            #s.append("NSE:BANKNIFTY")
            l=kite.ltp(s)
            q=kite.quote(s)
            print(l)
            print(q)
            if k in q:
                r["date"]=q[k]['timestamp']
                r["price"]=q[k]['last_price']
            else:
                r["date"]=q[k]['Error']
                r["price"]=q[k]['Error']        
        except Exception as e:
            r["date"]='Error'
            r["price"]=str(e)
        return r

        """
        print(type(list1))
        i = 0
        for dict1 in list1:
        i = i + 1
        if i>10:
            break
        print(dict1)
        """
