import sqlite3
import agent_config as ac
def getConn(db_name):
    full_path=ac.data_dir+'bhav\\'+ac.pc+'\\'+db_name
    conn = sqlite3.connect(full_path)
    return conn

def getTables(conn):
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = cursor.fetchall()
    table_list = [t[0] for t in tables]
    return table_list
def getColumns(conn, table_name):
    cursor = conn.cursor()
    cursor.execute(f"PRAGMA table_info({table_name});")
    columns = cursor.fetchall()
    column_list = [c[1] for c in columns]
    return column_list



#sample call
"""
    conn_fo=sdb.getConn('nse_fo.db')
    tbl=sdb.getTables(conn_fo)
    col=sdb.getColumns(conn_fo,"nsefo")
    print(col)
    exit(1)
"""