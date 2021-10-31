import time 
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys

def test1():
    browser = webdriver.Chrome()
    browser.implicitly_wait(30)
    browser.maximize_window()



test1()