p = "C:\\Users\\Rampal\\Dropbox\\AppDev\\Projects\\rcpro.in\\datafiles\\"
print(p)
if __name__ == "__main1__":

    from datetime import datetime
    sym = "NSE: SBIN"
    q = "State Bank of IndiaNSE: SBIN18,4.25 INR +4.60 \
        (2.56%)Closed: 19 Jun, 3:30 PM GMT+5:30 \xc2\xb7 DisclaimerPre-marketAfter hours  \
            ()1 day5 days1 month6 monthsYTD1 year5 yearsMax61.60USD ()  \xe2\x80\x8e10:30PM178180182184186Previousclose179.6510:00 AM11:00 AM12:00 PM1:00 PM2:00 PM3:00 PMNo chart available\
                Open180.30High184.95Low179.50Mkt cap1.65TP/E ratio7.10Div yield-Prev close179.6552-wk high373.8052-wk low149.45"
    q = q.upper()
    q = q.replace(sym,'|' + sym + '|')
    q = q.replace('INR','|INR|')
    q = q.replace('CLOSED:','|CLOSED:|')
    q = q.replace('GMT+','|GMT+')


    a1=q.split("|")
    print(a1[6])
    #print(a1)
    d=a1[6].strip().replace(",",f" {datetime.now().year},")
    print(d)
    d1 = datetime.strptime(d,"%d %b %Y, %I:%M %p")



    print(d1)
    for a in range(0 , len(a1)):
        #print (a1[a])
        pass
    #p = a1[2].strip().replace(",","")
    #print(float(p))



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

    a2=q1.split("|")
    print(q1)
    print(a2)

    for a in range(0 , len(a2)):
        print (f"{a} : {a2[a]}")
        


    i = q.index("52-WK HIGH")
    q3=q[i:]

    q3 = q3.replace('52-WK HIGH','52-WK HIGH|')
    q3 = q3.replace('52-WK LOW','|52-WK LOW|')

    a3=q3.split("|")
    print(a3)

    #print(a1[2].strip())


