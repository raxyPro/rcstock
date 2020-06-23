import time 
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC


def createDriverInstance():
    options = Options()
    #options.add_argument('--disable-infobars')
    #options.add_argument("start-maximized")
    driver = webdriver.Chrome(chrome_options=options)
    #n = Dimension(360,592);  
    #driver.manage().window().setPosition(new Point(0, 0))
    #driver.minimize_window()
    #driver.set_window_size(800,800)
    return driver


def createDriverInstanceFromExisting():
    session_id="037960ee8182a5ccf1857fbe7da5da28"
    executor_url="http://127.0.0.1:50639"
    options = Options()
    options.add_argument("--headless")
    capabilities = options.to_capabilities()
    driver = webdriver.Remote(command_executor=executor_url, desired_capabilities=capabilities)
    driver.session_id = session_id
    #print (driver.current_url)
    return driver

def login_icici(driver):
    ic="https://secure.icicidirect.com/IDirectTrading/customer/login.aspx"
    driver.get(ic)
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

def get_pf_page(driver):
    url="https://secure.icicidirect.com/IDirectTrading/Trading/Tradingpage.aspx?portfolio-eqpf"
    driver.get (url)

def read_save_pf_table(driver):
    xp1="//*[@id=\"ContentPlaceHolder1_pnlMain\"]/div[3]"
    ele=driver.find_element_by_xpath(xp1)
    ele.click()

    ele = driver.find_element_by_id("gridSource")
    ele.click()

    ele1 = ele.find_element_by_tag_name("tbody")
    trs = ele1.find_elements_by_tag_name("tr")
    
    str_csv = "stock,qty,BuyPrice,CurPrice" + "\n"
    
    for tr1 in trs:
        #print(tr1.get_attribute("innerText"))
        tds = tr1.find_elements_by_tag_name("td")
        l = ""
        if len(tds) == 12:
            q = tds[0].get_attribute("innerText") + "|"
            q = q.replace(chr(43),"")
            q = q.replace(chr(160),"")
            q = q.replace(chr(32),"")
            q = q.replace(chr(124),"")
            s=q
            i=0
            while i < len(q):
                #print (q[i] + "=" + str(ord(q[i])))
                i += 1

            q = tds[1].get_attribute("innerText") + "|"
            q1 = q.split(chr(10))
            

            l= l + s + "|"
            l= l + q1[0] + "|"
            l= l + tds[2].get_attribute("innerText") + "|"
            l= l + tds[3].get_attribute("innerText") 
            str_csv  = str_csv + l + "\n"

    #print(str_csv)
    f = open("pf.csv","w")
    f.write(str_csv)
    f.close 
    print("Portfolio Table Written")   


    a=0
    if a == 1:
        ele_eq  =   driver.find_element_by_id("hypPF")
        ele_eq.click()
        x="//*[@id='dvMenu']/ul/li[1]/div/ul/li[1]/a/label[1]"
        ele_eq = driver.find_element_by_xpath(x)
        ele_eq.click()
        #click on the right portion of website
        x="//*[@id='ContentPlaceHolder1_pnlMain']/div[3]"
        ele_eq = driver.find_element_by_xpath(x)
        print(ele_eq.text)
        ele_eq.click()
        #now click to get the excel file
        ele_eq  =   driver.find_element_by_id("hypfilter")
        ele_eq.click()


#---------- Main Flow Starts ------------- #
driver = createDriverInstance()
driver.implicitly_wait(10)
login_icici(driver)
get_pf_page(driver)
read_save_pf_table(driver)
time.sleep(40)
#---------- Main Flow Ends ------------- #

#readPortfolio
#selectNROPins
#readOpenPos
#doICICI()
#parseTable()
