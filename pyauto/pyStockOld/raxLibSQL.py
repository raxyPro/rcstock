def getrows(conn,sql):        
    cur=conn.cursor
    cur = conn.cursor()
    cur.execute(sql)
    rows = cur.fetchall()
    return rows
    
def TableExists(conn,table):
    sql = "SELECT name FROM sqlite_master WHERE type='table' AND name='"+table+"'";
    cur = conn.cursor()
    cur.execute(sql)
    rw=cur.fetchall()
    
    if len(rw)>0:return True
    else:return False
