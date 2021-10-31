#update kite keys
def method1():
    #https://docs.python.org/3/library/ftplib.html
    #not sure how to upload file in this method
    from ftplib import FTP
    h="ftp.rcpro.in"
    u="admin@rampalchauhan.com"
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

def method2():
    h="ftp.rcpro.in"
    u="16956148@rcpro.website"
    p="HostingFtp00$"
    #https://www.tutorialspoint.com/python_network_programming/python_ftp.htm
    import pysftp   
    with pysftp.Connection(h, username=u, password=p) as sftp:
        with sftp.cd('/rcpro.in/config'):           # temporarily chdir to allcode
            sftp.put('dailytoken.txt')  	# upload file to allcode/pycode on remote
            #sftp.get('remote_file')         # get a remote file    

if __name__ == "__main__":
    method1()
