import pickle
from selenium import webdriver

filename = 'dogs'
dogs_dict = { 'Ozzy': 3, 'Filou': 8, 'Luna': 5, 'Skippy': 10, 'Barco': 12, 'Balou': 9, 'Laika': 16 }
outfile = open(filename,'wb')
pickle.dump(dogs_dict,outfile)
outfile.close()
print("dict object saved")

filename = 'driver.object.binary'
outfile = open(filename,'wb')
driver = webdriver.Chrome()
url = "http://www.rediff.com"
driver.get(url)
pickle.dump(driver,outfile)
print("driver object saved")