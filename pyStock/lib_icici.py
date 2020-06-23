from selenium.webdriver.common.keys import Keys

def login_icici(driver):
    loginfieldname="ctl00$ContentPlaceHolder1$txtUserId"
    passfieldname="ctl00$ContentPlaceHolder1$txtPass"
    passDB="ctl00$ContentPlaceHolder1$txtDOB"
    sbtn="ctl00$ContentPlaceHolder1$lbtLogin"    
    elel = driver.find_element_by_name(loginfieldname)
    elel.send_keys('rampalxyz')
    elep = driver.find_element_by_name(passfieldname)
    elep.send_keys('critical1ic')
    eled = driver.find_element_by_name(passDB)
    eled.send_keys('04031973')
    eled.send_keys(Keys.RETURN)

def parseTable():

    #driver =  createDriverInstance()
    #driver.implicitly_wait(10)
    #url="http://127.0.0.1:5500/port_table.html"
    #driver.get(url)

    ele=driver.find_element_by_id("gridSource")
    #print(ele)
    tb=ele.find_element_by_xpath("//table/tbody")
    trs=tb.find_elements_by_tag_name("tr")
    print(type(trs))
    print(len(trs))
    #print(trs[0].text)
    for tr in trs:
        tds=tr.find_elements_by_tag_name("td")
        if len(tds) == 12:
            print(tr.text)
    #driver.save_screenshot('screenshot.png')
    #for row in ele.find_element_by_xpath(".//tr"):
     # get the text from all the td's from each row
        #print(ele)
        #print([td.text for td in row.xpath(".//td[@class='dddefault'"][text()])    
    #print(ele.innerHtml)
    try:
        element = WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.ID, "myDynamicElement")))
    except:
        a=0 
        #print("An exception occurred")        
    finally:
        driver.quit()
