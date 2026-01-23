#this i am building backtest for nifty straddle strategy

import time
import math
import os
import pandas as pd
import mysql.connector
try:
    from sqlalchemy import create_engine
except ImportError:  # keep a working fallback if SQLAlchemy isn't installed
    create_engine = None

import agent_config as ac

temp_dir = ac.temp_dir

pd.set_option("display.max_rows", None)
pd.set_option("display.max_columns", None)
pd.set_option("display.width", None)
pd.set_option("display.max_colwidth", None)


# -----------------------------
# MySQL connection from agent_config
# -----------------------------
def get_mysql_conn():
    MYSQL_CONFIG = {
        "host": "localhost",
        "user": "rax",
        "password": "512",
        "database": "stockdata",
        "port": 3306,
    }    
    cfg = MYSQL_CONFIG

    # Support both "clean" and your older "weird key" config style
    host = cfg.get("host") or cfg.get("localhost") or "localhost"
    user = cfg.get("user") or cfg.get("rax") or "rax"
    password = cfg.get("password") or cfg.get("512") or "512"
    database = cfg.get("database") or cfg.get("stockdata") or "stockdata"
    port = int(cfg.get("port") or cfg.get("3306") or 3306)

    return mysql.connector.connect(
        host=host,
        user=user,
        password=password,
        database=database,
        port=port,
        autocommit=False,
    )


def get_mysql_engine():
    if create_engine is None:
        return None

    MYSQL_CONFIG = {
        "host": "localhost",
        "user": "rax",
        "password": "512",
        "database": "stockdata",
        "port": 3306,
    }
    cfg = MYSQL_CONFIG

    host = cfg.get("host") or cfg.get("localhost") or "localhost"
    user = cfg.get("user") or cfg.get("rax") or "rax"
    password = cfg.get("password") or cfg.get("512") or "512"
    database = cfg.get("database") or cfg.get("stockdata") or "stockdata"
    port = int(cfg.get("port") or cfg.get("3306") or 3306)

    url = f"mysql+mysqlconnector://{user}:{password}@{host}:{port}/{database}"
    return create_engine(url, pool_pre_ping=True)


back_test={
    "stock": "NIFTY",
    "Strategy": "Sell Call Value 50 w,Sell Put Value 50 w",
    "start_date": "2025-08-01",
    "end_date": "2025-08-31",
    "lots": 10,
    "entry": "day open",
    "exit": "day close",
}


engine = get_mysql_engine()
cnx = get_mysql_conn() if engine is None else None
conn = engine if engine is not None else cnx

#df = pd.read_sql("SHOW CREATE TABLE tblfo", conn)
#print(df.iloc[0, 1])

#exit(1)
# --- MAIN DATA (dt window, plus lookahead for expiry availability) ---

if 0:
    print("start time:", time.ctime())
    qry = "SELECT * from tblfo where sym=%s and dt between %s and %s and opn<>0 and cls<>0"
    df = pd.read_sql(
        qry,
        conn,
        params=(back_test["stock"], back_test["start_date"], back_test["end_date"]),
    )
    df.to_csv("nifty_data.csv", index=False)
    print(df.head())
    print(len(df))
    print("end time:", time.ctime())



print("start time:", time.ctime())
df=pd.read_csv("nifty_data.csv")
print(df.head())
print("end time:", time.ctime())

# Get cash data from tblyahoo for the symbol
qry_cash = "SELECT * FROM tblyahoo WHERE sym=%s"
df_cash = pd.read_sql(qry_cash, conn, params=(back_test["stock"],))
print("Cash data:")
print(df_cash.head())

for dt in df['dt'].unique():
    df_day = df[df['dt'] == dt]
    cash_open=df_cash[df_cash['dt'] == dt]['opn'].values
    cash_close=df_cash[df_cash['dt'] == dt]['cls'].values
    print(f"cash_open: {cash_open}, cash_close: {cash_close}")
    #print(f"Processing date: {dt}, records: {len(df_day)}")