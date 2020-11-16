#using the selenium browser get the top 5 gainer and loosers
import time
import csv
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from bs4 import BeautifulSoup as BS
from urllib.request import Request, urlopen

url = 'http://www.waterwaysguide.org.au/waterwaysguide/access-point/4980/partial'
url='https://www.nseindia.com/live_market/dynaContent/live_analysis/top_gainers_losers.htm'

wc = webdriver.Chrome()
wc.get(url)
time.sleep(1)
tbl1 = wc.find_element_by_id("topGainers")

t=tbl1.get_attribute('innerHTML')
file=open("gain.htm","w+")
file.write(t)
file.close()

csvfile=open('NiftyGainers.csv', 'w', newline='') 
wr = csv.writer(csvfile)
i=0
for row in tbl1.find_elements_by_css_selector('tr'):
    #print(row.get_attribute('innerHTML'))
    
    if (i==0): 
        wr.writerow([d.text for d in row.find_elements_by_css_selector('th')])
        i  = i + 1
    else:
        wr.writerow([d.text for d in row.find_elements_by_css_selector('td')])
csvfile.close()

print("NiftyGainers.csv written succcessfully")

ele=wc.find_element_by_link_text("Losers")
ele.click();	
time.sleep(1)


tbl1 = wc.find_element_by_id("topLosers")
#t=tbl1.get_attribute('innerHTML')
#print(t)


csvfile=open('NiftyLoosers.csv', 'w', newline='') 
wr = csv.writer(csvfile)
for row in tbl1.find_elements_by_css_selector('tr'):
    if (i==0): 
        wr.writerow([d.text for d in row.find_elements_by_css_selector('th')])
        i  = i + 1
    else:
        wr.writerow([d.text for d in row.find_elements_by_css_selector('td')])
csvfile.close()


print("NiftyLoosers.csv written succcessfully")

#for i in range(1,50):
#    time.sleep(1)