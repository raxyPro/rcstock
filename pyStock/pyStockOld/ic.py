def ic_login():
    browser = webdriver.Chrome()
    ic="https://secure.icicidirect.com/IDirectTrading/customer/login.aspx"
    browser.get(ic)
    #linkElem = browser.find_element_by_link_text('Login')
    #linkElem.click()
    loginfieldname="ctl00$ContentPlaceHolder1$txtUserId"
    passfieldname="ctl00$ContentPlaceHolder1$txtPass"
    passDB="ctl00$ContentPlaceHolder1$txtDOB"
    emailElem = browser.find_element_by_id(loginfieldname)
    emailElem.send_keys('rampalxyz')
    emailElem1 = browser.find_element_by_id(passfieldname)
    emailElem1.send_keys('critical2ic')
    emailElem1 = browser.find_element_by_id(passfieldname)
    emailElem1.send_keys('04031973')
    emailElem1.submit()
    browser.get('https://www.screener.in/company/RELIANCE/consolidated/')
    time.sleep(2)

    html = browser.page_source
    print(html)
    file=open('scr.html','w')
    file.writelines(html)
    file.close
