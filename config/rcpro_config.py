import os
def getHomeDir():
    p=""
    if (os.name=="nt"):
        p="C:\\Users\\Rampal\\Dropbox\\AppDev\\Projects\\rcpro.in\\"
    else:
        p=r"/home/rcprhkdi/rcpro.in/"
    return p

localMySQL={'server':'localhost','user':'rax','paswd':'512','db':'rcPro','port':'3406'}

def logException(e):

    s=str(e)
    print((len(e.args)))
    print(e.args[0])
def logEvent(s):
    pass


if __name__=="__main__":
    print(getHomeDir())