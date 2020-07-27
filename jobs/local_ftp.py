import ftplib
def getFile(ftp, filename):
    try:
        ftp.retrbinary("RETR " + filename ,open(filename, 'wb').write)
    except:
        print ("Error")
 
s = "ftp.rcpro.in"
ftp = ftplib.FTP(s)
try:
    ftp.login("16956148@rcpro.website", "HostingFtp00$")
    data = []
    ftp.dir(data.append)
    ftp.quit()
    for line in data:
        pass
        #print ("-", line)
    #fetch file
    #print(ftplib.pwd())
    f="ichart-01-Jul-2020.csv"
    getFile(ftp,f)
   
except Exception as e:
    print(e)

