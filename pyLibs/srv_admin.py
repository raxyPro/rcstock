def CheckAdmin(cmd):
    if cmd == "msqll":
        return  check_for_my_sql('local')
    if cmd == "msqlr":
        return  check_for_my_sql('remote')
    return "Invalid Command"
def check_for_my_sql(par):
    import mysql.connector
    try:
        if par == 'local':
            mydb = mysql.connector.connect(  host="localhost",  user="rax",  password="512",  database = "stockdata")
        if par == 'remote':
            mydb = mysql.connector.connect(  host="158.220.106.75",  user="rax",  password="Admin00$",  database = "mysql")
        con = mydb.cursor()
        mydb.close()
        return "connect is successfull"
    except  Exception as e:
        return str(e)