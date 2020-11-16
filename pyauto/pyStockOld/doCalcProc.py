def update_task(conn, sql, task):
    try:
    
        cur = conn.cursor()
        cur.execute(sql)
        conn.commit()
        print('Update Successfull FOR ** ' + sql[0:100] + " **")
    except Exception as err:
        print('Query Failed: %s\nError: %s' % (sql, str(err)))  
        
def update_task_1(conn, sql, task):
    """
    update priority, begin_date, and end date of a task
    :param conn:
    :param task:
    :return: project id
    """
    sql = ''' UPDATE tasks
          SET priority = ? ,
              begin_date = ? ,
              end_date = ?
          WHERE id = ?'''
    cur = conn.cursor()
    cur.execute(sql, task)
    conn.commit()

def testData(conn):
    
    sql="""
    select cmDaily.symbol,cmDaily.last,foDaily.symbol,foDaily.lot from cmDaily 
        inner join FoDaily on series='EQ' and cmDaily.symbol = foDaily.SYMBOL 
        and cmdaily.timestamp='10-OCT-2019' and foDaily.timestamp='10-OCT-2019'
    """
                
    sql="""
    select  symbol,option_typ,strike_pr,close,ccls,copn,lot,premo,premc from foDaily 
    where 
    symbol='ACC' and foDaily.timestamp='10-OCT-2019' and foDaily.expiry_dt='31-Oct-2019' and open>0 and close>0
    Limit 5
    
    """     
    #sql = "select count(*) from fodaily where expiry_dt='31-Oct-2019'"    
    cur = conn.cursor()
    cur.execute(sql)
    rows = cur.fetchall()

    for row in rows:
        print(row)
