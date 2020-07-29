#reference - https://www.programcreek.com/python/example/103280/brotli.decompress
#updqgoog.py
#update Quote From Google
import os
if (os.name == "nt"):
  #print ("importing brotil")
  import brotli
import requests
from bs4 import BeautifulSoup
import mysql.connector
from datetime import datetime
import upd_pfdata as UPD
import pystock_conf as pConf


def getQuote(sym):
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
      f = open("quote.html","w+")
      str1 = str(brotli.decompress(r.content))
      f.write(str1)
    else:
      f = open("quote.html","wb+")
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

    return dic_quote

def updateData(ns,q_dict):
    mydb = pConf.getMSCon()
    con = mydb.cursor()  
    sql = "select count(*) from stockdata where nsecode='" + ns + "'"
    con.execute(sql)
    res1 = con.fetchall()
    r1 =res1[0][0]
    if r1 == 0:
        sql = f"insert into stockdata(nsecode) values('{ns}') "  
        con.execute(sql)
        mydb.commit()
        print(ns + " Inserted")

    sql = "select id,nsecode from stockdata where nsecode='" + ns + "'"
    con.execute(sql)
    res1 = con.fetchall()
    id1 = res1[0][0]

    n = q_dict["Name"]
    d = q_dict["pDate"]
    o = q_dict["Open"]
    h = q_dict["High"]
    l = q_dict["Low"]
    c = q_dict["Close"]
    pp = q_dict["Pclose"]
    h52= q_dict["52-wk high"]
    #l52= q_dict["52-wk low"]
    #qstr= q_dict["ResponseStr"]

    l52= 0
    qstr= ''

    #print(q_dict)  
    sql = f"update stockdata set nsecode='{ns}',nse_name='{n}',data_dt='{d}',o_p={o},o_h={h},o_l={l}, "
    sql = sql + f" o_c={c},o_prev={pp},h52={h52},l52={l52},googStr='{qstr}' where id={id1}"
    #print(sql)
    try:
      con.execute(sql)
      mydb.commit()
      print(ns + " Updated")  
    except:
      print("error....................")
      print(sql)        

def getQuoteForPF():
    mydb = pConf.getMSCon()
    con = mydb.cursor()
    sql = f"""SELECT p.id as PID,p.iccode,s.nsecode,s.stName , p.bprice, p.qty from tblportfolio p
    LEFT Join tblstockmaster s ON p.iccode = s.iccode
    
    """
    con.execute(sql)
    res = con.fetchall()
    for r in res:  
      ns=r[2]
      q_dict=getQuote("NSE: "+ns)
      updateData(ns,q_dict)  
    UPD.updateportfolio()

if __name__ == "__main1__":
    q_dict=getQuote("NSE: "+"RELIANCE")
    #q_dict={'Symbol': 'NSE: HDFCBANK', 'pDate': ' 19 JUN, 3:30 PM ', 'Name': 'HDFC BANK LIMITED', 'Open': 0.0, 'High': 0.0, 'Low': 0.0, 'Close': '1032.95', 'Pclose': 0.0, '52-wk high': '1305.50', '52-wk low': '738.75'}    
    print(q_dict)
    updateData("RELIANCE",q_dict)

if __name__ == "__main__":
    getQuoteForPF()
        

      
    
