#get icharts daily data and update into database
import requests
import pystock_conf as pConf
import csv
import copy

def getiChartData():
    url = "https://www.icharts.in/includes/screener/EODScan.php?export=1"
    response = requests.get(url)
    #print(response.content)
    f=open("ichart.csv","w+")
    f.write(response.text)
    f.close()

def createIChartTableinDB():
    tblname="iChartDaily"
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
                print(create_sql)
            else:
                #print(f'\t{row[0]} works in the {row[1]} department, and was born in {row[2]}.')
                if  (len(row)) > 0 :
                    #print(type(row))
                    line_count += 1
        print(f'Processed {line_count} lines.')

def updateIChartData():
    sql = "select * from information_schema.columns "
    sql += " where table_schema = 'iChartDaily' "
    sql += " order by table_name,ordinal_position"

    mydb = pConf.getMSCon()
    con = mydb.cursor()
    con.execute(sql)
    res = con.fetchall()
    print(type(res))
    
    i=0
    with open('ichart.csv') as csv_file:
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
                sql = "select * from iChartDaily where "
                p_s=row[cols.index('p_symbol')]
                p_d=row[cols.index('p_date')]
                sql = f"insert into iChartDaily(p_symbol,p_date) values('{p_s}','{p_d}') "
                con.execute(sql)
                mydb.commit()
                print(sql)
                #break
                #print(f'\t{row[0]} works in the {row[1]} department, and was born in {row[2]}.')
                #if  (len(row)) > 0 :
                    #print(type(row))
                line_count += 1

        print(f'Processed {line_count} lines.')

    #sql = "SELECT * FROM information_schema.tables WHERE table_schema = 'rcPro'  AND table_name = ''"
    
#getiChartData()
#createIChartTableinDB()
updateIChartData()