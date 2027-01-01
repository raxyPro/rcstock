import mysql.connector
import srv_env  # loads rcstock/.env
try:
    from sqlalchemy import create_engine
except ImportError:  # keep a working fallback if SQLAlchemy isn't installed
    create_engine = None




# -----------------------------
# MySQL connection from agent_config
# -----------------------------
def get_mysql_conn():
    MYSQL_CONFIG = {
        "host": "127.0.0.1",
        "user": "raxst",
        "password": srv_env.get("DB_PASS"),
        "database": "stockdata",
        "port": 3306,
    }    
    cfg = MYSQL_CONFIG

    # Support both "clean" and your older "weird key" config style
    host = cfg.get("host") or cfg.get("localhost") or "127.0.0.1"
    user = cfg.get("user") or cfg.get("rax") or "raxst"
    password = cfg.get("password") or ""
    database = cfg.get("database") or cfg.get("stockdata") or "stockdata"
    port = int(cfg.get("port") or cfg.get("3306") or 3306)

    #print(f"Connecting to MySQL: host={host}, user={user}, database={database}, port={port}")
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
        "host": "127.0.0.1",
        "user": "raxst",
        "password": srv_env.get("DB_PASS"),
        "database": "stockdata",
        "port": 3306,
    }
    #print(f"MYSQL_CONFIG={MYSQL_CONFIG}")
    cfg = MYSQL_CONFIG

    host = cfg.get("host") or cfg.get("localhost") or "127.0.0.1"
    user = cfg.get("user") or cfg.get("rax") or "raxst"
    password = cfg.get("password") or ""
    database = cfg.get("database") or cfg.get("stockdata") or "stockdata"
    port = int(cfg.get("port") or cfg.get("3306") or 3306)

    url = f"mysql+mysqlconnector://{user}:{password}@{host}:{port}/{database}"
    return create_engine(url, pool_pre_ping=True)

def getConn():
    return get_mysql_conn()

def getEngine():
    return get_mysql_engine()

engine = get_mysql_engine()
cnx = get_mysql_conn() if engine is None else None
conn = engine if engine is not None else cnx


#ignore below 

SQL = [
    """
    CREATE TABLE tblbtrun (
        ID INT PRIMARY KEY AUTO_INCREMENT,
        backtest_name VARCHAR(200),
        backtest_params TEXT,
        run_date DATETIME DEFAULT CURRENT_TIMESTAMP,
        profit FLOAT,
        data TEXT
    )
    CREATE INDEX idx_backtest_name ON tblbtrun(backtest_name)
    """
]
