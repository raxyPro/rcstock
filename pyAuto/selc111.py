import time 
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys

def test():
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
        

def test1():
    browser = webdriver.Chrome()
    #print (webdriver.session_id)

    browser.get('https://www.screener.in/company/RELIANCE/consolidated/')
    #ele=browser.find_element_by_tag_name('html')
    #type(ele)
    html = browser.page_source
    print(html)
    file=open('scr.html','w')
    file.writelines(html)
    file.close
        

def nseLive():
    browser = webdriver.Chrome()
    #print (webdriver.session_id)

    browser.get('https://www.nseindia.com/')
    #ele=browser.find_element_by_tag_name('html')
    #type(ele)
    html = browser.page_source
    print(html)
    file=open('nse.html','w')
    file.writelines(html)
    file.close

def invLive():
    browser = webdriver.Chrome()
    #print (webdriver.session_id)

    browser.get('https://www.investing.com/')
    #ele=browser.find_element_by_tag_name('html')
    #type(ele)
    html = browser.page_source
    print(html)
    file=open('inv.html','w')
    file.writelines(html)
    file.close


invLive()