
    # pip install "sshtunnel==0.4.0" "paramiko<3" "PyMySQL==1.0.2"
def test2():
    from sshtunnel import SSHTunnelForwarder
    import pymysql

    SSH_HOST = "server270.web-hosting.com"
    SSH_PORT = 21098
    SSH_USER = "rcprhkdi"

    # Use EITHER a password or a private key (.ppk won't work here; use OpenSSH PEM)
    SSH_PASSWORD = "HostingMain99$"
    SSH_KEY = None # r"C:\Users\you\.ssh\namecheap_key.pem"  # or "/home/you/.ssh/namecheap_key.pem"

    DB_USER = "rcprhkdi_rcpro"
    DB_PASS = "rcPro2025$"
    DB_NAME = "rcprhkdi_rcpro"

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
        password="rcPro2025$",
        database="rcprhkdi_rcpro"
    )
    print(conn.is_connected())
    conn.close()
    """

import sys
print(sys.executable)