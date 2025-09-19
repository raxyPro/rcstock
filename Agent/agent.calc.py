#find mutlbegget stock
import sqlite3
from turtle import pd
from numpy import select
import pandas as pd
import agent_config as ac

dhan_db="C:\\Users\\Hp\\ramsc-od\\OneDrive\\Data\\temp\\dhan.db"
import srv_db as sdb

GET_DATA=False
if GET_DATA:
    # Convert decimal.Decimal columns to float for SQLite compatibility
    start_time = pd.Timestamp.now()
    print("data load starated at ", start_time)
    res,df=sdb.getDF("select * from tbldhan")
    for col in df.columns:
        if df[col].dtype == 'object' and df[col].apply(lambda x: isinstance(x, float) or isinstance(x, int)).all() == False:
            try:
                df[col] = df[col].astype(float)
            except Exception:
                pass

    conn = sqlite3.connect(dhan_db)
    df.to_sql("tbldhan", conn, if_exists="replace", index=False)
    conn.commit()
    print("data loaded successfully and it took ", pd.Timestamp.now() - start_time)
    conn.close()

UPDATE_DEF=True
if UPDATE_DEF:
    start_time = ac.start_tracker("started def ")
    conn = sqlite3.connect(dhan_db)
    # Check if 'dt_num' column already exists before adding
    cursor = conn.execute("PRAGMA table_info(tbldhan);")
    columns = [row[1] for row in cursor.fetchall()]
    if 'dt_num' not in columns:
        conn.execute("ALTER TABLE tbldhan ADD COLUMN dt_num INTEGER;")
    conn.execute("UPDATE tbldhan SET dt_num = CAST(REPLACE(dt, '-', '') AS INTEGER) WHERE dt IS NOT NULL;")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_tbldhan_dt_num ON tbldhan(dt_num);")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_tbldhan_sym ON tbldhan(sym, dt);")
    conn.commit()
    print("index created successfully and it took ", pd.Timestamp.now() - start_time)
    conn.close()
    end_time = ac.end_tracker(start_time,"end def ")

