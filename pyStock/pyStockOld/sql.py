import sqlite3
from sqlite3 import Error

def create_table(conn, create_table_sql):
    """ create a table from the create_table_sql statement
    :param conn: Connection object
    :param create_table_sql: a CREATE TABLE statement
    :return:
    """
    try:
        c = conn.cursor()
        c.execute(create_table_sql)
    except Error as e:
        print(e)
        
def create_connection(db_file):
    conn = None
    try:
        sql_create_projects_table = """ CREATE TABLE IF NOT EXISTS projects (
                                        id integer PRIMARY KEY,
                                        name text NOT NULL,
                                        begin_date text,
                                        end_date text
                                    ); """
        conn = sqlite3.connect(db_file)
        print(sqlite3.version)
        if conn is not None:
            create_table(conn,sql_create_projects_table)
    except Error as e:
        print(e)
    finally:
        if conn:
            conn.close()


create_connection(r"C:\raxFiles\sqlite\raxDB.db")