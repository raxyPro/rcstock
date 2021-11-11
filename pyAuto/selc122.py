from selenium import webdriver
from selenium.webdriver.chrome.options import Options

chrome_options = Options()
chrome_options.add_experimental_option("debuggerAddress", "127.0.0.1:51347")
#Change chrome driver path accordingly
chrome_driver = "C:\raxFiles\Python-Drivers\chromedriver_win32\chromedriver.exe"
driver = webdriver.Chrome(chrome_driver, chrome_options=chrome_options)
#print (driver.title)
browser = webdriver.Chrome()
browser.get('https://www.screener.in/login/')