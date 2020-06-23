#Program to download the NseFO Bhav and Cash Bhav and save them to a folder
#import urllib2
#https://pymotw.com/2/zipfile/

import sys
import conf_nse as nc
import os
import csv
import os.path

import requests
from requests.exceptions import HTTPError

from zipfile import ZipFile
from urllib.request import urlopen

def GetNSaveLotData():
    #if (os.path.exists("folot.csv")):
    #    print("file exists");
    #else:
    #    print("file does not exists");
    
    response=requests.get('https://www.nseindia.com/content/fo/fo_mktlots.csv')

    if response.status_code == 200:
        print('Success!')
    elif response.status_code == 404:
        print('Not Found.')
    

    #print (response.content)
    #print (response.headers)

    f= open("folot.csv","w+")
    f.write (response.text);
    f.close 
    
    print("Market Lot Data Saved.....")
    #csvfile=open('folot.csv');
    #readCSV = csv.reader(csvfile, delimiter=',');
    #f1= open("folot1.csv","a")
    #for row in readCSV:
    #   print(row)
    #print(row[0])
    #print(row[0],row[1],row[2],)
    #    if (row[0]!='Derivatives on Individual Securities'):
    #        f1.write(row[0] + "," + row[1] + "," + row[2] + '\n')
    #print("new file is written");
    #f1.close
    



def SaveNetFileold(urlpath,flpath):
    try:
        #print(urlpath)
        LastError='Successfull download'
        #response = urlopen(urlpath)
        req = requests.get(urlpath)       
        print(req.status_code)
        print (response.info())
        fl=open(flpath,'w')
        html = response.read()
        fl.writelines(html)
        fl.close()
        print (html)
        print('file processed');
        response.close()  # best practice to close the file
    except Exception as e:
        LastError= str(e) + ' ' +  urlpath
    return LastError;

def SaveNetFile(urlpath,flpath):
    try:
        #print(urlpath)
        LastError='Successfull download'
        #response = urlopen(urlpath)
        req = requests.get(urlpath)       
        print(req)
        fl=open(flpath,'wb')
        for chunk in req.iter_content(chunk_size=128):
                fl.write(chunk)
        #html='this is nothing'
        #fl.writelines(html)
        fl.close()
        print("unzipping below files ---- " + flpath)
        with ZipFile(flpath, 'r') as zipObj:
        # Extract all the contents of zip file in current directory
            zipObj.extractall(nc.NSE_DATA_PATH)
        #print (html)
        #print('file processed');
        
    except Exception as e:
        LastError= str(e) + ' ' +  urlpath
    return LastError;


def GetNSaveCashData(DT):

    cm='cm'+DT.replace('-','')+'bhav'

    cmDate=nc.NSE_DATA_PATH+'cm'+DT.replace('-','')+'bhav'
    print(cmDate)

    path_nseco='https://www.nseindia.com/content/historical/EQUITIES/' + DT[7:]+'/' + DT[3:6] +  '/' + cm + '.csv.zip'
    

    print(path_nseco)

    
    f=cmDate + ".csv"
    if (os.path.isfile(f) == False ):
        LastError=SaveNetFile(path_nseco,cmDate+'.zip')
        print(LastError)
    else:
        print(f + " Already Exists")
        

def GetNSaveFOData(DT):

    fo='fo'+DT.replace('-','')+'bhav'

    foDate=nc.NSE_DATA_PATH+'fo'+DT.replace('-','')+'bhav'
    print(foDate)

    path_nsefo='https://www.nseindia.com/content/historical/DERIVATIVES/'+ DT[7:]+'/' + DT[3:6] +  '/'+ fo + '.csv.zip'

    print(path_nsefo)

    f=foDate + ".csv"
    if (os.path.isfile(f) == False ):
        LastError=SaveNetFile(path_nsefo,foDate+'.zip')
        print(LastError)
    else:
        print(f + " Already Exists")


if (len(sys.argv)>1):
    nc.DATE_GETD=sys.argv[1]

if __name__ == '__main__':
    GetNSaveCashData(nc.DATE_GETD)
    #GetNSaveFOData(nc.DATE_GETD)
    #GetNSaveLotData()
