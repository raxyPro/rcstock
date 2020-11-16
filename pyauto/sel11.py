from selenium import webdriver
browser = webdriver.Firefox()
browser.get('https://www.screener.in/company/RELIANCE/consolidated/')

try:
    elem = browser.find_element_by_id('quick-ratios-placeholder')
    print('Found <%s> element with that class name!' % (elem.tag_name))
except:
    print('Was not able to find an element with that name.')