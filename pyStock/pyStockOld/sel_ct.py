#cleartrip.ae

import time 
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys


driver = webdriver.Firefox()
ic="https://cleartrip.ae"
driver.get(ic)

elel = driver.find_element_by_id("FromTag")

ele1.sendkey("AUH")

for i in range(0,100):
    time.sleep(i)
