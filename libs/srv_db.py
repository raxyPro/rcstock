def postGress():

    import psycopg2
    import yfinance as yf
    import pandas as pd

    # Database connection details (replace with your actual credentials)
    dbname = "raxStock24"
    dbuser = "rax"
    dbpassword = "512"
    dbhost = "localhost"
    dbport = "5432 "  # Usually 5432 for PostgreSQL

    # Connect to PostgreSQL database
    try:
        conn = psycopg2.connect(dbname=dbname, user=dbuser, password=dbpassword, host=dbhost, port=dbport)
        cur = conn.cursor()
        print("data connected successfully")
        sym='ITC'
        fetchSaveYahooData(sym)

        # Read data into a DataFrame
        df = pd.read_sql(sql, conn)
        df.head()

    except Exception as e:
        print("Error :", e)
        exit(1)

    finally:
        if conn:
            cur.close()
            conn.close()
            print("Database connection closed")

def postGress_sqlAlchemy():
    import pandas as pd
    from sqlalchemy import create_engine

    # Database connection details (replace with your actual credentials)
    dbname = "raxStock24"
    dbuser = "rax"
    dbpassword = "512"
    dbhost = "localhost"
    dbport = "5432 "  # Usually 5432 for PostgreSQL

    # Create a SQLAlchemy engine
    engine = create_engine(f"postgresql://{dbuser}:{dbpassword}@{dbhost}/{dbname}")

    # SQL query to read data
    sql = f"""
    SELECT * FROM public.tblstockbhav where symbol='ITC'
    """


    # Read data into a DataFrame
    df = pd.read_sql(sql, engine)

    # Print the DataFrame (optional)
    display(HTML(df.to_html()))
    # Close the connection (engine connection is automatically managed)