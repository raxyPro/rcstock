import time 
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import lib_icici as lici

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
def doICICI():
    browser = webdriver.Chrome()
    browser.implicitly_wait(10)
    ic="https://secure.icicidirect.com/IDirectTrading/customer/login.aspx"
    browser.get(ic)
    #linkElem = browser.find_element_by_link_text('Login')
    #linkElem.click()
    li.login_icici(browser)
    ele_eq  =   browser.find_element_by_id("hypPF")
    ele_eq.click()
    x="//*[@id='dvMenu']/ul/li[1]/div/ul/li[1]/a/label[1]"
    ele_eq = browser.find_element_by_xpath(x)
    ele_eq.click()

    ele_eq  =   browser.find_element_by_id("hypfilter")
    ele_eq.click()


    for i in range (1 , 50):
        time.sleep(1)
    # read the latest portfolio and save it to mysql

    #eled.submit()
    #eles.browser.find_element_by_name(stbn)
    #eles.click()

def createDriverInstance():
    options = Options()
    options.add_argument('--disable-infobars')
    #options.add_argument("start-maximized")
    driver = webdriver.Chrome(chrome_options=options, port=9515)
    #n = Dimension(360,592);  
    #driver.manage().window().setPosition(new Point(0, 0))
    #driver.minimize_window()
    driver.set_window_size(800,800)
    return driver



# Start flow
driver =  createDriverInstance()
driver.implicitly_wait(10)
url="http://127.0.0.1:5500/port_table.html"
driver.get(url)
lici.login_icici
lici.selectNREPins
lici.readPortfolio
lici.selectNROPins
lici.readOpenPos
#doICICI()
#parseTable()
