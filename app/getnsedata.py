#pip install nsetools
from nsetools import Nse
nse = Nse()
print (nse)
q = nse.get_quote('infy')
print(q)
print(nse.get_index_list())
all_stock_codes = nse.get_stock_codes()
print(all_stock_codes)
print(nse.get_fno_lot_sizes())

