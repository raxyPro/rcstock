
def get_config():    
    import platform
    pc=platform.node().upper()
    #print(pc)
    config={}
    if pc=="I5HP-LP":
        config={
            'nsefiles': 'C:\\Users\\Hp\\ramsc-od\\OneDrive\\Data\\nsefiles\\2025\\',
            'mysqlcon':{'host':'localhost','user':'rax','password':'512','database':'stockdata','port':3306},
            'mysqlcon-live':{'host':'localhost','user':'rcprhkdi_rax','password':'rcPro2025$','database':'rcprhkdi_rcpro','port':3310}
        }
    elif pc=="SERVER270.WEB-HOSTING.COM":
        config={
            'nsefiles': '/home/rcprhkdi/data/nsefiles/2025/',
            'mysqlcon':{'host':'localhost','user':'rcprhkdi_rax','password':'rcPro2025$','database':'rcprhkdi_rcpro','port':3306}
        }
    return config

if __name__ == "__main__":
    #get_config()
    #testmscon()
    pass