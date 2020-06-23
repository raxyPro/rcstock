from selenium import webdriver
driver2 = webdriver.Chrome()

executor_url="http://127.0.0.1:61517"
session_id="7cae2fcf7ef7de3df23db29a82eeb59a"

driver2 = webdriver.Remote(command_executor=executor_url, desired_capabilities={})
driver2.session_id = session_id
print (driver2.current_url)
driver2.get("www.microsoft.com")