#get icharts daily data and update into database
import requests
import pystock_conf as pConf
import csv

def getiChartData():
    url = "https://www.icharts.in/includes/screener/EODScan.php?export=1"
    response = requests.get(url)
    #print(response.content)
    f=open("ichart.csv","w+")
    f.write(response.text)
    f.close()

def createIChartTableinDB():
    tblname="iChartDaily"
    #sql = "SELECT * FROM information_schema.tables WHERE table_schema = 'rcPro'  AND table_name = ''"
    sql = f"SELECT * FROM information_schema.tables WHERE table_schema = 'rcPro'  AND table_name = '{tblname}' LIMIT 1"
    mydb = pConf.getMSCon()
    con = mydb.cursor()
    con.execute(sql)
    res = con.fetchall()
    if (len(res)==0):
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
                        if f_d.has_key(s):
                            print(f_d[s])
                        create_sql+= f"{s} decimal(10,2) NULL," + "\n"    
                    create_sql += " ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;"
                    #print(create_sql)
                else:
                    #print(f'\t{row[0]} works in the {row[1]} department, and was born in {row[2]}.')
                    if  (len(row)) > 0 :
                        #print(type(row))
                        line_count += 1
            print(f'Processed {line_count} lines.')

#getiChartData()
createIChartTableinDB()