#program to get chart of bse 30 stock

import time
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

bse30stocks = {'Reliance','SBIN'}
#bse30stocks = {'Reliance','SBIN'}

def createDriverInstance():
    options = Options()
    options.add_argument('--disable-infobars')
    driver = webdriver.Chrome(chrome_options=options)
    #driver.set_window_position(100,100)
    #driver.set_window_size(1280,1024)
    return driver


driver = createDriverInstance()
driver.implicitly_wait(10)

for b in bse30stocks:
    #print (b)
    url = "https://chartink.com/stocks/" + b + ".html"
    print(url)
    driver.get(url)
    ele = driver.find_elements_by_tag_name("iframe")
    #for e in ele:
    #    print(e.src)
    #print(len(ele))    
    #driver.switch_to_frame("ChartImage")  
    #driver.switchTo().frame(0)
    driver.switch_to.frame("ChartImage")
    #ele1 = WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.ID, "saverbutton"))
    time.sleep(5)
    ele = driver.find_element_by_id("saverbutton")
    ele.click()
    time.sleep(5)