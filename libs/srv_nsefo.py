import pandas as pd
def doColumnSanity():
    column_mapping = {
    'TradDt': 'dt',
    'TckrSymb': 'sym',
    'FinInstrmNm': 'cont',
    'NewBrdLotQty': 'lot',
    'XpryDt': 'expdt',
    'StrkPric': 'stk',
    'OptnTp': 'opt',
    'OpnPric': 'opn',
    'HghPric': 'hgh',
    'LwPric': 'low',
    'ClsPric': 'cls',
    'LastPric': 'lst',
    'PrvsClsgPric': 'pcls',
    'UndrlygPric': 'cash',
    'SttlmPric': 'stlcls',
    'OpnIntrst': 'oi',
    'ChngInOpnIntrst': 'chg_oi',
    'TtlTradgVol': 'tvol',
    'TtlTrfVal': 'tval',
    'TtlNbOfTxsExctd': 'notrn'
    }
    cols_to_delete=['BizDt', 'Sgmt', 'Src', 'FinInstrmTp', 'FinInstrmId', 'ISIN', 'SctySrs', 'FininstrmActlXpryDt','SsnId','Rmks','Rsvd1','Rsvd2','Rsvd3','Rsvd4']
    return column_mapping,cols_to_delete
def getNSEDailyFile(fl):
    df=pd.read_csv(fl)
    column_mapping, cols_to_delete = doColumnSanity()
    df.drop(columns=cols_to_delete, inplace=True)
    df.rename(columns=column_mapping, inplace=True)
    
    return df

