def sc_login():
    browser = webdriver.Chrome()
    browser.get('https://www.screener.in/login/')
    #linkElem = browser.find_element_by_link_text('Login')
    #linkElem.click()

    emailElem = browser.find_element_by_id('id_username')
    emailElem.send_keys('rampalxyz@gmail.com')
    emailElem1 = browser.find_element_by_id('id_password')
    emailElem1.send_keys('ras1sc')
    emailElem1.submit()
    browser.get('https://www.screener.in/company/RELIANCE/consolidated/')
    time.sleep(2)

    html = browser.page_source
    print(html)
    file=open('scr.html','w')
    file.writelines(html)
    file.close
