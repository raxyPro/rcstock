def createDriverInstance():
    options = Options()
    options.add_argument('--disable-infobars')
    #options.add_argument("start-maximized")
    driver = webdriver.Chrome(chrome_options=options, port=9515)
    #n = Dimension(360,592);  
    #driver.manage().window().setPosition(new Point(0, 0))
    #driver.minimize_window()
    driver.set_window_size(800,800)
    return driver