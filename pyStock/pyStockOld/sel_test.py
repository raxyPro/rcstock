import time 
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys

def ic_login():
    browser = webdriver.Chrome()
    start="file:///C:/Users/ramsc/Dropbox/Code/pyStock/test_ic.html"
    #start="http://localhost/test.html"
    browser.get(start)


    #time.sleep(2)

   

# select by visible text

    #select = Select(browser.find_element_by_name('fruits'))

    # select by visible text
    #select.select_by_visible_text('Banana')
    #x="//*[@id="ctl00"]/div[2]/ul/li[5]/div/ul/li[1]/div/ul/li[1]/a/label[1]"
    
    #print(res)
    #html = res.get_attributes('outerHTML')
    #print(html)
    #res.click()
    
    #res = browser.find_element_by_partial_link_text('Open')
    x="/html/body/ul/li[9]"
    res=browser.find_elements_by_xpath(x)
    
    print(res)
    print(res.get_attribute('outerHTML'))
    
    
    #for res in results:        print(res)
    
    #time.sleep(1)
    #sel.select_by_visible_text('Mumbai')
    #print(results)
    #time.sleep(1)
    # sel1 = browser.find_element_by_id("qldata")
    # #print(sel1.text)
    # ele2 = sel1.find_element_by_id("ulqldata")
    # ele3 = ele2.find_elements_by_tag_name("li")
    
    
    #print(ele3)
    #for ln in ele3:
    #    print(ln.text)
    #ele3[1].click()
    
    #t=browser.find_element_by_link_text('Open Positions (F&O)')
    #t.click()
    #print(results[0].text)
    


    #elel = browser.find_element_by_id("ulqldata")
    #print(ele1)
    #elel.send_keys(Keys.RETURN)
    
    
    for i in range (1 , 50):
        time.sleep(1)

    #html = browser.page_source
    #print(html)
    #file=open('ic.html','w')
    #file.writelines(html)
    #file.close


ic_login()