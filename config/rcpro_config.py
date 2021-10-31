import os
def getEnv():
    if "AppDev" in os.getcwd():
        return "Dev"
    if "rcpro.in-stage" in os.getcwd():
        return "Stage"
    if "rcprhkdi" in os.getcwd():        
        return "Live"

def getHomeDir():
    e=getEnv()
    home_p=""
    if e == "Dev":
        home_p="C:\\Users\\Rampal\\Dropbox\\AppDev\\Projects\\rcpro.in\\"
    if e == "Stage":
        home_p="C:\\raxWork\\rcpro.in-stage\\"
    if e == "Live":
        home_p="//home//rcprhkdi//rcpro.in/"
    return home_p

def getDataDir():
    e=getEnv()
    home_p=""
    if e == "Dev":
        home_p="C:\\Users\\Rampal\\Dropbox\\AppDev\\Projects\\rcpro.in\\datafiles\\"
    if e == "Stage":
        home_p="C:\\raxWork\\rcpro.in-stage\\datafiles\\"
    if e == "Live":
        home_p="//home//rcprhkdi//rcpro.in//datafiles"
    return home_p


localMySQL={'server':'localhost','user':'rax','paswd':'512','db':'rcPro','port':'3406'}

def logException(e):

    s=str(e)
    print((len(e.args)))
    print(e.args[0])
def logEvent(s):
    pass


if __name__=="__main__":
    print(getHomeDir())