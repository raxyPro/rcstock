import os
import agent_env  # loads .env

    # pip install "sshtunnel==0.4.0" "paramiko<3" "PyMySQL==1.0.2"
def test2():
    from sshtunnel import SSHTunnelForwarder
    import pymysql

    SSH_HOST = os.getenv("REMOTE_SSH_HOST")
    SSH_PORT = int(os.getenv("REMOTE_SSH_PORT", "21098"))
    SSH_USER = os.getenv("REMOTE_SSH_USER")

    # Use EITHER a password or a private key (.ppk won't work here; use OpenSSH PEM)
    SSH_PASSWORD = os.getenv("REMOTE_SSH_PASSWORD")
    SSH_KEY = None # r"C:\Users\you\.ssh\namecheap_key.pem"  # or "/home/you/.ssh/namecheap_key.pem"

    DB_USER = os.getenv("REMOTE_DB_USER")
    DB_PASS = os.getenv("REMOTE_DB_PASS")
    DB_NAME = os.getenv("REMOTE_DB_NAME")

    # Tunnel local port -> remote MySQL 127.0.0.1:3306
    with SSHTunnelForwarder(
        (SSH_HOST, SSH_PORT),
        ssh_username=SSH_USER,
        ssh_password=SSH_PASSWORD,           # or None if using key
        ssh_pkey=SSH_KEY,                    # comment this if using password
        remote_bind_address=("127.0.0.1", 3306),
        local_bind_address=("127.0.0.1", 3310),  # or ( "127.0.0.1", 0 ) to pick a free port
    ) as tunnel:
        # If you used port 0 above, use tunnel.local_bind_port here.
        conn = pymysql.connect(
            host="127.0.0.1",
            port=tunnel.local_bind_port,
            user=DB_USER,
            password=DB_PASS,
            database=DB_NAME,
        )
        with conn.cursor() as cur:
            cur.execute("SELECT DATABASE(), NOW()")
            print(cur.fetchone())
        conn.close()

    

def test1():
    print("before load Pandas ...")
    import os
    os.environ["OPENBLAS_NUM_THREADS"] = "1"
    os.environ["OMP_NUM_THREADS"] = "1"

    import pandas as pd

    import pandas as pd

    print("after load Pandas ...")

    """
    import mysql.connector
    conn = mysql.connector.connect(
        host="localhost",
        user="rcprhkdi_rax",
        password=os.getenv("REMOTE_DB_PASS"),
        database="rcprhkdi_rcpro"
    )
    print(conn.is_connected())
    conn.close()
    """

def test3():
    import yfinance as yf
    import pandas as pd

    tickers = [
        "INFY", "WIT", "IBN", "HDB",  # example ADR tickers
        "^DJI",                       # Dow Jones Industrial Average
        "^NDX"                        # NASDAQ 100 Index
    ]
    data = yf.download(tickers, period="3mo", interval="1d", auto_adjust=False)

    # Flatten MultiIndex columns if present
    if isinstance(data.columns, pd.MultiIndex):
        data.columns = [f"{col[1]}_{col[0]}" for col in data.columns]

    # Reshape to tidy format
    df = data.reset_index()
    long = df.melt(id_vars="Date", var_name="Ticker_Field", value_name="Value")
    long[["Ticker", "Field"]] = long["Ticker_Field"].str.rsplit("_", n=1, expand=True)
    long = long.pivot_table(index=["Date", "Ticker"], columns="Field", values="Value").reset_index()

    # ✅ Get only the last day for all tickers
    last_date = long["Date"].max()
    last_day = long[long["Date"] == last_date]

    print(last_day)



if __name__ == "__main__":
    test3()