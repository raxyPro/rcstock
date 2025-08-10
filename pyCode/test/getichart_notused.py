#get icharts daily data and update into database
import requests
import pystock_conf as PYC
import csv
import copy
from datetime import datetime


def iChartDataExists():
    dt=datetime.now().strftime("%d-%m-%Y")

    sql = "SELECT count(*) FROM `ichartdaily`"
    sql += f"where TRIM(DATE_FORMAT(p_date, '%d-%m-%Y'))='{dt}'"

    mydb = PYC.getMSCon()
    con = mydb.cursor()
    con.execute(sql)
    res = con.fetchall()
    print("ichart ", int(res[0][0])," already exists")
    if int(res[0][0]) > 1000:
        return True
    else:
        return False

def getiChartData():
    url = "https://www.icharts.in/includes/screener/EODScan.php?export=1"
    response = requests.get(url)
    #print (response.headers)
    #print(response.content)

    dt=datetime.now().strftime("%d-%b-%Y")
    dpath=PYC.getDataPath()
    fl=f"{dpath}ichart-{dt}.csv"

    f=open(fl,"w+")
    f.write(response.text)
    f.close()
    print("file successfully downloaded",fl)
    
def createIChartTableinDB():
    tblname="ichartdaily"
    with open('ichart.csv') as csv_file:
        csv_reader = csv.reader(csv_file, delimiter=',')
        line_count = 0    
        f_d={'p_symbol':'varchar(15)' ,'candle':'varchar(100)' , 'p_date' : 'DateTime'}
        for row in csv_reader:
            if line_count == 0:
                print(f'Column names are {", ".join(row)}')
                line_count += 1
                create_sql = "create table " + tblname + "(" + "\n"    
                create_sql += " `id` int(11) NOT NULL," + "\n"    
                for s in row:
                    data_type="decimal(10,2)"
                    if s in f_d:
                        data_type=f_d[s]
                    create_sql+= f"{s} {data_type} NULL," + "\n"    
                create_sql += " ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;"
                #print(create_sql)
            else:
                #print(f'\t{row[0]} works in the {row[1]} department, and was born in {row[2]}.')
                if  (len(row)) > 0 :
                    #print(type(row))
                    line_count += 1
        print(f'Processed {line_count} lines.')

def updateIChartData():
    sql = "select * from information_schema.columns "
    sql += " where table_schema = 'ichartdaily' "
    sql += " order by table_name,ordinal_position"

    mydb = PYC.getMSCon()
    con = mydb.cursor()
    con.execute(sql)
    res = con.fetchall()
    #print(type(res))
    
    i=0
    dt=datetime.now().strftime("%d-%b-%Y")
    dpath=PYC.getDataPath()
    fl=f"{dpath}ichart-{dt}.csv"
    
    with open(fl) as csv_file:
        csv_reader = csv.reader(csv_file, delimiter=',')
        line_count = 0    
        f_d={'p_symbol':'varchar(15)' ,'candle':'varchar(100)' , 'p_date' : 'DateTime'}
        
        for row in csv_reader:
            i+=1
            if line_count == 0:
                
                cols = row.copy()
                #print(type(cols))
                #print(cols)
                #print(cols[0])
                #print(row)
                print(cols.index('p_symbol'))
                #break
                line_count += 1
            else:
                if len(row) == 0:
                    continue
                #print (row)
                
                p_s=row[cols.index('p_symbol')]
                p_d=row[cols.index('p_date')]
                sql = f"select * from ichartdaily where p_symbol='{p_s}' and p_date='{p_d}'"
                con.execute(sql)
                res = con.fetchall()
                if len(res)==0:
                    sql = f"insert into ichartdaily(p_symbol,p_date) values('{p_s}','{p_d}') "
                    con.execute(sql)
                    mydb.commit()
                    #print(f"inserted {p_s} {p_d}")
                else:
                    pass
                    #print("record found",p_s,p_d)
                sql = "update ichartdaily set "
                for s in cols:
                    if row[cols.index(s)]=="":
                        continue
                    if s=="p_symbol":
                        pass
                    elif s=="p_date":
                        pass
                    elif s=="candle":
                        sql +=f" {s} = '{row[cols.index(s)]}',"
                    else:
                        sql +=f" {s} = {row[cols.index(s)]},"
                        #print(s,row[cols.index(s)])
                sql = sql[0:len(sql)-1]
                sql += f"  where p_symbol='{p_s}' and p_date='{p_d}'"
                #print(sql)
                #break
                con.execute(sql)
                mydb.commit()                
                #print(f"update {p_s} {p_d}")
                #break
                #print(f'\t{row[0]} works in the {row[1]} department, and was born in {row[2]}.')
                #if  (len(row)) > 0 :
                    #print(type(row))
                line_count += 1
        print(f'Processed {line_count} lines. iChart Updated Successfully')

def ProcessJob():
    #sql = "SELECT * FROM information_schema.tables WHERE table_schema = 'rcPro'  AND table_name = ''"
    try:
        print("started ichart data download and update",datetime.now())
        if iChartDataExists() == False:
            getiChartData()
            #createIChartTableinDB()
            updateIChartData()
            print("ended ",datetime.now())
    except Exception as e:
        print("error",str(e))

if __name__=="__main__":
    ProcessJob()
    #iChartDataExists()