from app.clsTrades import clsTradeSABO
obj = clsTradeSABO()
obj.gen_trades('2024-10-31','2024-10-25','DIXON')
print(obj.test())
#print(obj.gen_trades1('2021-09-30','NIFTY','2021-10-07'))