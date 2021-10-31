#------------------------------------
#---- get price from nsetools
#------------------------------------

from datetime import datetime
import ServiceUtil as SU

def getPriceNSEToolsDate():
    ns = 'RELIANCE'
    q_dict=getPriceNSETools(ns)
    #print(q_dict)
    d = q_dict["pDate"]
    return d


def getPriceNSETools(ns):
    from nsetools import Nse
    oNse = Nse()
    q = oNse.get_quote(ns)
    if q:
        pass
    else:
        print(ns + " no value returned from oNse.get_quote")
        return {}

    q_dict={}
    dt=q['secDate']
    dt1=dt.split(" ")[0]
    tm1=dt.split(" ")[1]
    if tm1=="00:00:00":
        tm1="15:30:00"
    dt=datetime.strptime(dt1+ " "+tm1,"%d-%b-%Y %H:%M:%S")
    print(dt)
    #dtstr=f"{dt.year}-{dt.month}-{dt.day} {dt.hour}:{dt.minute}:{dt.second}"

    #exit(1)
    
    q_dict["pDate"]=dt
    q_dict["Name"]=q['companyName'].replace("'","~")
    q_dict["Open"]=q['open']
    q_dict["Low"]=q['dayLow']
    q_dict["High"]=q['dayHigh']
    c = q['closePrice']
    l = q['lastPrice']
    if c == 0:
      c=l
    q_dict["Close"]=c
    #q_dict["Last"]=q['lastPrice']
    q_dict["PrevClose"]=0
    q_dict["52-wk high"]=q['high52']
    q_dict["52-wk low"]=q['low52']
    if int(q_dict["Open"])==0 or int(q_dict["Close"]) ==0 or int(q_dict["High"]) ==0 or int(q_dict["Close"])==00:
      print ("error in data", q_dict)
      exit(1)
    #print(q_dict)
    
    return q_dict



def getKiteQuote(symlist):
    import config_rc as conf
    from kiteconnect import KiteConnect
    def readAccessCode():
        f = open(conf.access_code, "r")
        k = f.read()
        ka = k.split("_")
        k = ka[1]
        f.close
        return k

    def setKite():
        api_key = "ntjirikhzleu7v2u"
        api_secret = "j7qxsxv8hd5p9zerqfpagivztmvazcxh"
        kite = KiteConnect(api_key=api_key)
        access_token = readAccessCode()
        # access_token="B8NDDIREhJ8W6cDkt7m8jGpTC2B6B1iG"
        kite.set_access_token(access_token)
        return kite
    # -- get Quotesfrom Kites
    kite = setKite()
    quotes = kite.quote(symlist)
    return quotes

def getGoogleQuote(sym):
    # -- get data from google
    import os
    if (os.name == "nt"):
        pass
    import requests
    from bs4 import BeautifulSoup

    sym = sym.upper()
    head= \
    {'Connection': 'keep-alive', \
    'Cache-Control': 'max-age=0', \
    'Upgrade-Insecure-Requests': '1', \
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/83.0.4103.106 Safari/537.36', \
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.9' , \
    'Sec-Fetch-Site': 'none', \
    'Sec-Fetch-Mode': 'navigate', \
    'Sec-Fetch-User': '?1', \
    'Sec-Fetch-Dest': 'document', \
    'Accept-Encoding': 'gzip, deflate, br', \
    'Accept-Language': 'en-US,en;q=0.9,und;q=0.8'}

    #u="https://www.rediff.com"
    #u = "https://www.nseindia.com/get-quotes/equity?symbol=ACC"
    #u = "https://www1.nseindia.com/live_market/dynaContent/live_watch/get_quote/GetQuote.jsp?symbol=ACC&illiquid=0&smeFlag=0&itpFlag=0"
    #u = "http://localhost/rcpro-ng/test1.php"
    u="https://www.google.com/search?q="  + sym
    #u="https://www.google.com/search?sxsrf=ALeKk02rN5HRVayhi3H3t4xN4nESMjA6dg%3A1592589132238&ei=TPvsXr-WDqaelwTXmLB4&q=NSE%3AACC&oq=NSE%3AACC&gs_lcp=CgZwc3ktYWIQAzoECAAQRzoECCMQJzoFCAAQkQI6BQgAELEDOgcIABCDARBDOgoIABCDARAUEIcCOgIIADoECAAQQzoHCAAQsQMQQ1DZvANYiMIDYN_GA2gAcAN4AIABmwKIAcsLkgEFMC40LjOYAQCgAQGqAQdnd3Mtd2l6&sclient=psy-ab&ved=0ahUKEwi_7P_ruI7qAhUmz4UKHVcMDA8Q4dUDCAw&uact=5"
    r = requests.get(u,headers=head)
    #print(r.headers)
    #print(r)
    
    #str1=str(r.headers)
    #print(os.name)
    if (os.name=="nt"):
      f = open("../test/quote.html", "w+")
      #str1 = str(brotli.decompress(r.content)) #TO UNCOMMENT to work properly
      str1 = "" ##TO COMMENT to work properly
      f.write(str1)
    else:
      f = open("../test/quote.html", "wb+")
      str1 = r.content
      #print(str1)
      f.write(str1)
    #print(str1)
    
    f.close 

    str1 = str(str1)
    soup = BeautifulSoup(str1, 'html.parser')

    frm1 = soup.find(id="knowledge-finance-wholepage__entity-summary")
    #print(help(frm1))
    #f = open("quote.html","w+")
    #f.write(frm1.prettify())
    #f.write(frm1.text)
    #f.write(help(frm1))
    q=frm1.text.capitalize()

    
    #q = "State Bank of IndiaNSE: SBIN184.25 INR +4.60 (2.56%)Closed: 19 Jun, 3:30 PM GMT+5:30 \xc2\xb7 DisclaimerPre-marketAfter hours   ()1 day5 days1 month6 monthsYTD1 year5 yearsMax61.60USD ()  \xe2\x80\x8e10:30PM178180182184186Previousclose179.6510:00 AM11:00 AM12:00 PM1:00 PM2:00 PM3:00 PMNo chart availableOpen180.30High184.95Low179.50Mkt cap1.65TP/E ratio7.10Div yield-Prev close179.6552-wk high373.8052-wk low149.45"
    #q = "Hdfc bank limitednse: hdfcbank1,079.95 inr \xe2\x88\x9239.15 (3.50%)closed: 27 jul, 3:30 pm ist \xc2\xb7 disclaimerpre-marketafter hours   ()1 day5 days1 month6 monthsytd1 year5 yearsmax61.60usd ()  \xe2\x80\x8e10:30pm1,0701,0801,0901,1001,1101,120previousclose1,119.1010:00 am11:00 am12:00 pm1:00 pm2:00 pm3:00 pmno chart availableopen1,099.85high1,103.00low1,075.35mkt cap5.93tp/e ratio20.86div yield0.69%prev close1,119.1052-wk high1,305.5052-wk low738.75    
    q = q.upper()
    q = q.replace(sym,'|' + sym + '|')
    q = q.replace('INR','|INR|')
    q = q.replace('CLOSED:','|CLOSED:|')
    q = q.replace('GMT+','|GMT+')

    a=q.split("|")

    print("------------")
    print(q)
    print("------------")    
    

    d=a[6].strip().replace(",",f" {datetime.now().year},")
    if (os.name=="nt"):
      print(d)
      d1 = datetime.strptime(d,"%d %b %Y, %I:%M %p")
    else:
      d1 = datetime.strptime(d,"%b %d %Y, %I:%M %p")
    i = q.index("OPEN")
    q1=q[i:]

    q1 = q1.replace('52-WK HIGH','|52-WK-H|')
    q1 = q1.replace('52-WK LOW','|52-WK-L|')
    q1 = q1.replace('OPEN','OPEN|')
    q1 = q1.replace('HIGH','|HIGH|')
    q1 = q1.replace('LOW','|LOW|')
    q1 = q1.replace('PREV CLOSE','|PREV CLOSE|')
    q1 = q1.replace('MKT CAP','|MKT CAP|')
    q1 = q1.replace('P/E RATIO','|P/E RATIO|')
    q1 = q1.replace('DIV YIELD','|DIV YIELD|')

    a1=q1.split("|")


    i = q.index("52-WK HIGH")
    #print(a1)
    q2=q[i:]
    q2 = q2.replace('52-WK HIGH','52-WK HIGH|')
    q2 = q2.replace('52-WK LOW','|52-WK LOW|')
    a2=q2.split("|")
    #print(a2)
    f.close

    dic_quote={}
    dic_quote["Symbol"] = sym
    dic_quote["pDate"] = d1
    dic_quote["Name"] = a[0].strip()
    dic_quote["Open"] = a1[1].replace(",","").strip()
    dic_quote["High"] = a1[3].replace(",","").strip()
    dic_quote["Low"] = a1[5].replace(",","").strip()
    dic_quote["Close"] = a[2].replace(",","").strip()
    dic_quote["Pclose"] = a1[13].replace(",","").strip()
    dic_quote["52-wk high"] = a2[1].replace(",","").strip()
    dic_quote["52-wk low"] = a2[3].replace(",","").strip()
    dic_quote["ResponseStr"] = q


#---
#-- update price using kite
#----

def getLtpYahoo(slist):
    l=[]

    d = {}
    for s in slist:

        d1 = {}
        import yfinance as yf
        # Interval required 5 minutes
        data = yf.download(tickers=f'{s}.NS', period='1d', interval='1m')
        # Print data
        data = data.sort_values(by=['Datetime'], ascending=False)
        tm = data.index[0].to_pydatetime()
        dt = f"{tm.year}-{tm.month}-{tm.day} {tm.hour}:{tm.minute}"
        d1["last_trade_time"]=dt
        d1["last_price"] =data.iloc[0].Close
        d[s] = d1
        #l.append(d)
    return d

def sendAlert(email_notify,mobile_notify,msg):
    try:
        if email_notify:
            SU.sendEmail(f"Rax Stock Alert {msg}",msg)
        if mobile_notify:
            #sendPushBullet(msg)
            SU.sendSlack(msg)
            return True
    except Exception as e:
        print(e)
        return False


if __name__ == "__main__":
    #q = getQuote("NSE:RELIANCE")
    q = getPriceNSETools("RELIANCE")
    print(q)


