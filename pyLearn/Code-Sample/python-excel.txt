import xlrd

loc = r"C:\Users\Rampal\Dropbox\DigitalFiles\Investing\TradePositions.xlsx"
wb = xlrd.open_workbook(loc) 
st_num=2
sheet = wb.sheet_by_index(st_num) 
# For row 0 and column 0 
print(sheet.cell_value(0, 0)) 
print(loc)
#OneTimeExecution
#PYC.exeSQL("delete  from tbltradepos")

print("No of Cols",sheet.ncols) 
print("No of Rows",sheet.nrows) 
for i in range(sheet.ncols): 
    print(sheet.cell_value(0, i)) 
print(type(sheet.row_values(1)))

for i in range(1 , sheet.nrows):
    l = sheet.row_values(i)
    print(l)
#Date	Stock 	Company Name	Qty	bPrice	Cmp	 Capital 	 PL 	 PLP 	 Direction 

"""
for i in range(1 , sheet.nrows):
    l = sheet.row_values(i)
    d,ic,cont,q,bp,cp,cap,pl,plp,ls,k=l[:11]
    dt=PYC.getXLDate(int(d))
    print(ic)
    sql = f"select * from tbltradepos where tradekey='{k}'"
    b,ret=PYC.getData(sql)
    if (b==False):
        print("Failed to get data")
        break
    if ret:
        print("Data found for ", k, ret)
    else:
        print("No data found for ",k)
        sql="INSERT INTO tbltradepos (tradekey,datestart,contract,iccode)"
        sql = sql + f"VALUES ('{k}', '{dt}', '{cont}', '{ic}')"
        if PYC.exeSQL(sql)==False:
            print(sql)
            break
    sql = f"update tbltradepos set qty={q},bprice={bp},cprice={cp} where tradekey='{k}'"
    if PYC.exeSQL(sql)==False:
        print(sql)
        break
"""