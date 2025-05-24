def ProcessFOFiles():
    import pystock_conf as pc
    import os
    res,df=pc.getDF("select * from tblfiles")
    #get the files in directory into a list
    #print(df.head(10))
    lst_db=df['fname'].tolist()
    #print(lst_db[:10])
    import srv_NseData as nse
    directory_path = 'C:\\Users\\Hp\\OneDrive\\nseZips\\2025\\'
    lst_os=os.listdir(directory_path)
    #print(lst_os[:10])
    for file in lst_os:
        if file not in lst_db:
            print(file)
            
            if file.startswith("BhavCopy_NSE_FO"):
                print("Importing FO")
                nse.importNseOptionFile(directory_path, file)
                nse.doFOCalc()
            if file.startswith("BhavCopy_NSE_CM"):
                print(file,"Importing CM")
                nse.importNseCashFile(directory_path, file)
                

            #exit(1)

if __name__ == "__main__":
    import sys

    print(sys.argv)
    if len(sys.argv)==1:
        print("No arguments passed")
        exit()  
    act=sys.argv[1]
    if act=="UZ":
        #Step 1 - download the option files from NSE
        import srv_NseData as nse
        nse.unZipNseFiles(directory_path = 'C:\\Users\\Hp\\OneDrive\\nseZips\\2024\\')        
    if act=="FO":
        ProcessFOFiles()
    if act=="YH":
        #step 2 - download the yahoo data
        import srv_yahoo as yoh
        yoh.getYahoo500Data()
    pass



