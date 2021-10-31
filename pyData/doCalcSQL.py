import conf_nse as nc

sql_add_col_fo=[]

#sql_add_col_fo.append('ALTER TABLE foDaily ADD copn REAL')
#sql_add_col_fo.append('ALTER TABLE foDaily ADD ccls REAL')
#sql_add_col_fo.append('ALTER TABLE foDaily ADD premo REAL')
#sql_add_col_fo.append('ALTER TABLE foDaily ADD premc REAL')
#sql_add_col_fo.append('ALTER TABLE foDaily ADD lot REAL')
#sql_add_col_fo.append('update lots set symbol=trim(symbol)')
#sql_add_col_fo.append(

sql_update_fo1="""

UPDATE fodaily
SET 
    lot =(  SELECT lotSize FROM lots WHERE lots.SYMBOL=foDaily.SYMBOL),
    copn = (select OPEN from cmDaily where series='EQ' and cmDaily.symbol=foDaily.symbol and timestamp='DATE_CALC'),
    ccls = (select CLOSE from cmDaily where series='EQ' and cmDaily.symbol=foDaily.symbol and timestamp='DATE_CALC'),
    premc = lot*close,        
    premo = lot*open
WHERE
    foDaily.timestamp='DATE_CALC' and foDaily.expiry_dt='EXP_DT'
"""
sql_update_fo1=sql_update_fo1.replace('DATE_CALC',nc.DATE_CALC)
sql_update_fo1=sql_update_fo1.replace('EXP_DT',nc.EXP_DT)


#update lot and cash price yahoo tables

sql_update_lot="""
UPDATE fodaily
SET
    lot =(  SELECT lotSize FROM lots WHERE lots.SYMBOL=foDaily.SYMBOL),
    copn = (select OPEN from yahoo where yahoo.symbol=foDaily.symbol and bhavdate='20191016'),
    ccls = (select close from yahoo where yahoo.symbol=foDaily.symbol and bhavdate='20191016'),
    premc = lot*close,
    premo = lot*open
WHERE
    foDaily.timestamp='16-OCT-2019' and foDaily.expiry_dt='31-Oct-2019'
"""