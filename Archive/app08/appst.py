from os import path 
from flask import Flask, jsonify
from flask import request 
from flask import render_template
from flask import redirect
from flask import url_for

from flask_cors import CORS
import importlib

import json

app = Flask(__name__)
CORS(app)  # This will enable CORS for all routes
#---------#
# IF THE FILE RUN IN NO DEBUG MODE THEN CHANGES WILL NOT RELAODED

#app.config['TEMPLATES_AUTO_RELOAD'] = True
#app.config['SEND_FILE_MAX_AGE_DEFAULT
@app.route('/data', methods=['GET','POST'])
def dataService():    
    print("entered adminService")
    import srv_Data as dsrv
    importlib.reload(dsrv)
    ret= dsrv.doDataAction(request.args,request.json)
    #print(ret)
    return ret

@app.route('/pfService', methods=['GET','POST'])
def admin():    

    print("entered pf")
    import cls_pf as cpf
    importlib.reload(cpf)
    ocpf = cpf.clsPortfolio()
    return ocpf.htService(request.args,request.frms)
    


@app.route('/adminService', methods=['GET','POST'])
def adminService():    

    print("entered adminService")
    import admin as adm   
    importlib.reload(adm)
    ret= adm.doAdminAction(request.args,request.json)
    #print(ret)
    return ret


@app.route('/trade', methods=['GET'])
def tradeAction():    
    print("entered")
    import trade as trd
    
    importlib.reload(trd)
    ret= trd.doTradeAction(request.args)
    print(ret)
    return ret

@app.route('/OptionReport', methods=['GET'])
def OptionReport():    
    print("entered OptionReport",str(request.args))
    import option as opt
    importlib.reload(opt)
    ret= opt.getOptionReport(request.args)
    #print(ret)
    return ret

@app.route('/stockMaster', methods=['GET'])
def stockMaster():
    print("entered")
    import srv_StockMaster as sm
    importlib.reload(sm)
    grp=request.args.get('grp')
    tbl = sm.listStock(grp)
    #print(tbl)
    return tbl

@app.route('/getfodata', methods=['GET'])
def getFOData():
    # Replace this with your actual data fetching logic
    data = {
        'stock': 'ABC',
        'price': 123.45,
        'volume': 1000
    }
    
    # Create a string variable to store the table data
    table_string = "<table border='1'>"
    table_string += "<tr><th>Stock</th><th>Price</th><th>Volume</th></tr>"
    table_string += f"<tr><td>{data['stock']}</td><td>{data['price']}</td><td>{data['volume']}</td></tr>"
    table_string += "</table>"
    print(table_string)
    return table_string


@app.route('/checkAdmin', methods=['GET'])
def CheckAdmin():
    import srv_admin as sa
    cmd = request.args.get('cmd')
    ret  = sa.CheckAdmin(cmd)
    return ret


def get_data():
    import mysql.connector
    mydb = mysql.connector.connect(  host="localhost",  user="rax",  password="512",  database = "stockdata")
    #mydb = mysql.connector.connect(  host="158.220.106.75",  user="rax",  password="Admin00$",  database = "mysql")
    con = mydb.cursor()    
    mycursor = mydb.cursor()

    # Execute the SQL query to fetch data from the "user" table
    mycursor.execute("SELECT * FROM tbluser")

    # Fetch all rows from the query result
    rows = mycursor.fetchall()

    # Create a string variable to store the table data
    table_string = "<table"

    # Iterate over each row and append its data to the string variable
    for row in rows:
        table_string += "<tr>"
        for value in row:
            table_string += "<td>" + str(value) + "</td>"
        table_string += "</tr>"
    table_string = table_string + "</table"

    # Close the database connection
    mydb.close()
    return table_string

#---- Goals and Missions
@app.route('/')
def show_root():
    #ret=check_for_my_sql()
    ret=get_data()
    print(ret)
    return render_template("ic_home.html",mysql_status=ret)


if __name__ == "__main__":
   app.run(debug = False)
   #app.run(host='127.0.0.1', port=801)

