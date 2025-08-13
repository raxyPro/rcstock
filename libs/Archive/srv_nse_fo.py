#https://www.bseindia.com/markets/marketinfo/BhavCopy.aspx
#https://www.nseindia.com/all-reports

#THIS IS PROCESSING OLD FORMAT

import pandas as pd
import numpy as np



def load_nse_files_into_df():
    #Setting up FO Data Frame
    nse_file_path = "c:\\raxData\\nseFiles\\"
    fo_file= nse_file_path + "fo21APR2023bhav.csv"
    fo = pd.read_csv(fo_file)
    #fo.shape
# - setting up db
    fo.rename(columns=lambda x: x.lower(),inplace=True)
    fo.rename(columns=lambda x: x.strip(),inplace=True)
    fo.rename(columns={'option_typ':'typ'},inplace=True)



    fo_work = nse_file_path + "fo21APR2023bhav_work.csv"
    fo.to_csv(fo_work)


    """
    l=[]
    l.append(fo)
    fo_file = "data//fo02MAR2021bhav.csv"
    fo = pd.read_csv(fo_file)
    fo.shape
    l.append(fo)
    fo = pd.concat(l, axis=0, ignore_index=True)
    fo
    fo.shape
    """

if __name__=="__main__":
    load_nse_files_into_df()