import time
from selenium import webdriver

driver = webdriver.Chrome()
executor_url = driver.command_executor._url
session_id = driver.session_id
driver.get("http://tarunlalwani.com")

print (session_id)
print (executor_url) 

time.sleep(50)
#driver2 = webdriver.Remote(command_executor=executor_url, desired_capabilities={})
#driver2.session_id = session_id
#print (driver2.current_url)



def getNseCodeBhav(driver,st):
    url = "https://www.nseindia.com/get-quotes/equity?symbol="+st
    driver.get(url)
    ele = driver.find_element_by_id("priceInfoTable")
    print(ele.get_attribute("innerHtml"))


def useBrowser():
    session_id="0e71d623d1c14ff0fd87da1d99ca9523"
    executor_url="http://127.0.0.1:56861"
    driver2 = webdriver.Remote(command_executor=executor_url,desired_capabilities={})
    driver2.session_id = session_id
    print(driver2.current_url)
    driver2.get('http://www.yahoo.com')
    
def ic_code_later():
    time.sleep(1)
    elem = browser.find_element_by_link_text("Select Account")
    #print(elem)
    elem.click()
    
    time.sleep(1)
 
    sel1 = browser.find_element_by_id("drpAccount")
    print(sel1)
    sel1.send_keys(Keys.DOWN) 
    
    time.sleep(1)
    
    elem = browser.find_element_by_name("ctl00$hypSelectMDP")
    #print(elem)
    elem.click()
    
    t=browser.find_elements_by_partial_link_text('Open Positions')
    print(t[1])
    t.click


    #browser.get("https://secure.icicidirect.com/IDirectTrading/Trading/Tradingpage.aspx?fno-fnohome")
    
    #sel1 = browser.find_element_by_id("qldata")
    #print(sel1.text)
    #ele2 = sel1.find_element_by_id("ulqldata")
    #ele3 = ele2.find_elements_by_tag_name("li")
    
    #t = ele3[1]
    #print(t.tbroext)
    #t=browser.find_element_by_link_text('Open Positions (F&O)')
    #t.send_keys(Keys.RETURN)
    
    #browser.execute_script('AjaxPageLoad'(fno,'fnohome')")
    
    for i in range (1 , 50):
        time.sleep(1)

    #html = browser.page_source
    #print(html)
    #file=open('ic.html','w')
    #file.writelines(html)
    #file.close


    #print(ele.get_attribute("innerHTML"))

    #xp1="//*[@id='gridSource']/tbody[1]/tr[2]/td[1]/a[2]"
    #ele  =   driver.find_element_by_xpath(xp1)
    #ele.click()

    #elem = driver.find_element_by_xpath("//*")
    #source_code = elem.get_attribute("outerHTML")
    #print(source_code)

    #fl = open("pf.html","w")
    #fl.write(source_code.encode('utf8'))
    #fl.close()

    #ele = driver.find_elements_by_tag_name("iframe")
    #print(len(ele))
    #print(ele.text())
    #id="//*[@id='dvProducts']"
    #ele_eq  =   driver.find_element_by_id(id)
    #ele_eq.click()


def parseTable(drive):

    #driver =  createDriverInstance()
    #driver.implicitly_wait(10)
    #url="http://127.0.0.1:5500/port_table.html"
    #driver.get(url)

    #x="//*[@id='dvfilter']/div[2]/ul/li[2]/img[1]"
    #ele = driver.find_elements_by_tag_name(x)
    #ele.click()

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

#getNseCodeBhav(driver,"ACC")


#driver = createDriverInstanceFromExisting()