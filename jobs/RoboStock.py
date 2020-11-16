#login to upstox and generate key
#steps
#login to upstocks, first level authentication

import tkinter
from tkinter import messagebox

import time
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC


def createDriverInstance():
    options = Options()
    options.add_argument('--disable-infobars')
    driver = webdriver.Chrome(chrome_options=options)
    driver.implicitly_wait(10) #wait for 10 second
    #driver.set_window_position(100,100)
    #driver.set_window_size(1280,1024)
    return driver


def upstox_trade_login():
    
    url = "https://pro.upstox.com/login"
    driver = createDriverInstance()
    driver.get(url)
    ele = driver.find_element_by_name("userCode")
    ele.send_keys("315447")


    ele = driver.find_element_by_name("password")
    ele.send_keys("Rampal00$")


    ele = driver.find_element_by_id("submitLogin")
    ele.click()

    ele = driver.find_element_by_id("passcode")
    ele.send_keys("1997")


def upstox_api_login():
    url = "https://kite.trade/connect/login?api_key=ntjirikhzleu7v2u&v=3"
    #driver = createDriverInstance()
    driver.get(url)


    ele = driver.find_element_by_id("userid")
    ele.send_keys("GR5224")


    ele = driver.find_element_by_id("password")
    ele.send_keys("Simple00$")

    p = "//*[@id='container']/div/div/div/form/div[4]/button"
    ele = driver.find_element_by_xpath(p)
    ele.click()
    time.sleep(1)

    
    ele = driver.find_element_by_id("pin")
    ele.send_keys("556955")
    p="//*[@id='container']/div/div/div/form/div[3]/button"
    ele = driver.find_element_by_xpath(p)
    ele.click()
    

#upstox_api_login()
def helloCallBack():
   #messagebox.showinfo( "Hello Python", "Hello World")
   driver.get("http://www.microsoft.com")

def helloCallBack1():
   #messagebox.showinfo( "Hello Python", "Hello World")
   driver.get("http://www.rediff.com")

#driver = createDriverInstance()
#driver.get("https://www.microsoft.com")

top = tkinter.Tk()
# Code to add widgets will go here...
B = tkinter.Button(top, text ="Launch Microsoft", command = helloCallBack)
C = tkinter.Button(top, text ="Launch Rediff", command = helloCallBack1)
B.pack()
C.pack()
top.mainloop()