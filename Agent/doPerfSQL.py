import conf_nse as nc

sql="""

select  symbol,option_typ,strike_pr,close,ccls,copn,lot,premo,premc from foDaily 
where 
symbol='ACC' and foDaily.timestamp='10-OCT-2019' and foDaily.expiry_dt='31-Oct-2019' and open>0 and close>0
Limit 5
"""

sql1="""
  SELECT distinct symbol,lot from fodaily
  """ 
  

sql2="""
select cmDaily.symbol,cmDaily.last,foDaily.symbol,foDaily.lot from cmDaily 
    inner join FoDaily on series='EQ' and cmDaily.symbol = foDaily.SYMBOL 
    and cmdaily.timestamp='10-OCT-2019' and foDaily.timestamp='10-OCT-2019'
"""


sql4 = "select count(*) from fodaily where expiry_dt='31-Oct-2019'"  

sql_bse_30="""

select timestamp,cmDaily.symbol,open,close from cmDaily  inner join NseMaster on cmDaily.Symbol = NseMaster.Symbol 
and cmDaily.timestamp = 'DATE_PERF'  and nse50='Y' and series='EQ'

"""
sql_bse_30=sql_bse_30.replace('DATE_PERF',nc.DATE_PERF)

sql_bse_301="""

select cmDaily.symbol,open,close,(((close-open)/open) * 100) as GL from cmDaily  inner join NseMaster on cmDaily.Symbol = NseMaster.Symbol 
and cmDaily.timestamp = 'DATE_PERF'  and nse50='Y' and series='EQ'

"""




