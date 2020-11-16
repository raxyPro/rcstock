#login to upstox and generate key
#steps
#login to upstocks, first level authentication
import config_rc as conf
import tkinter
from tkinter import messagebox

import time
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from kiteconnect import KiteTicker
from kiteconnect import KiteConnect
api_key = "ntjirikhzleu7v2u"
api_secret = "j7qxsxv8hd5p9zerqfpagivztmvazcxh"


def copy_key_remote():
    #https://docs.python.org/3/library/ftplib.html
    #not sure how to upload file in this method
    from ftplib import FTP
    h="ftp.rcpro.in"
    u="16956148@rcpro.website"
    p='HostingFtp00$'
    try:
        ftp = FTP(h)
        ftp.login(user=u,passwd=p)
        #print(ftp.getwelcome())
        ftp.cwd('rcpro.in/config')
        print(ftp.retrlines('LIST'))
        fn=r"C:\Users\Rampal\Dropbox\AppDev\Projects\rcpro.in\config\dailytoken.txt"
        file=open(fn,"rb")
        ftp.storlines('STOR dailytoken.txt',file)
        print(ftp.retrlines('LIST'))
        #ftp.close()
        ftp.quit()
    except Exception as e:
        print("FTP error",str(e))

def readKey():
    f=open(conf.request_token,"r")
    k=f.read()
    ka=k.split("_")
    k=ka[1]
    f.close
    return k

def createDriverInstance():
    options = Options()
    options.add_argument('--disable-infobars')
    driver = webdriver.Chrome(chrome_options=options)
    driver.implicitly_wait(10) #wait for 10 second
    #driver.set_window_position(100,100)
    #driver.set_window_size(1280,1024)
    return driver

def genSession(rt):
        # Redirect the user to the login url obtained
        # from kite.login_url(), and receive the request_token
        # from the registered redirect url after the login flow.
        # Once you have the request_token, obtain the access_token
        # as follows.
        kite=KiteConnect(api_key=api_key)
        d = kite.generate_session(rt, api_secret=api_secret)
        print(d)
        act=d['access_token']
        print(act)
        kite.set_access_token(act)
        f = open(conf.daily_token_file,"w")
        f.write(f"Token_{act}_")
        f.close
        return True
        #print(kite.holdings())
        #print(kite.positions())

def getRequestToen():

    url = "https://kite.trade/connect/login?api_key=ntjirikhzleu7v2u&v=3"
    driver = createDriverInstance()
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

def nav_to_prod():
    url = "https://rcpro.in/app/home"
    driver = createDriverInstance()
    driver.get(url)
    time.sleep(5)


getRequestToen()
time.sleep(2)    

req_t = readKey()
print(req_t)
genSession (req_t)
copy_key_remote()
nav_to_prod()

