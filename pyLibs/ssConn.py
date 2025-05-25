import pyodbc
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
import pandas as pd

class SQLConnectionManager:
    """
    Manages connections to a SQL Server database using pyodbc and SQLAlchemy.

    Connection properties are defined internally within the class.
    This class supports context management for pyodbc connections and provides
    methods to get and close a SQLAlchemy engine.
    """

    def __init__(self):
        """
        Initializes the connection properties for the SQL Server.
        """
        # Define connection properties
        self.server = '93.127.139.171'
        self.port = '14333'
        self.user = 'rax'
        self.password = '512'
        self.database = 'rcpro'
        self._connection = None  # For pyodbc direct connection
        self._engine = None      # For SQLAlchemy engine

        # IMPORTANT: You must have the appropriate ODBC driver for SQL Server installed on your system.
        # Common drivers include 'ODBC Driver 17 for SQL Server' or 'SQL Server Native Client 11.0'.
        # Adjust this driver name based on what you have installed.
        self.odbc_driver = '{ODBC Driver 17 for SQL Server}'

    def open_connection(self) -> pyodbc.Connection:
        """
        Opens a pyodbc connection to the SQL Server.

        Constructs the connection string using the class's internal properties.
        Returns the pyodbc connection object on success, None on failure.
        """
        try:
            # Construct the connection string for pyodbc
            # Note: The port is typically appended to the server name for pyodbc
            conn_str = (
                f'DRIVER={self.odbc_driver};'
                f'SERVER={self.server},{self.port};'
                f'DATABASE={self.database};'
                f'UID={self.user};'
                f'PWD={self.password};'
            )

            self._connection = pyodbc.connect(conn_str)
            print("pyodbc Connection opened successfully!")
            return self._connection
        except pyodbc.Error as e:
            # pyodbc.Error is the exception class for pyodbc issues
            print(f"Error opening pyodbc connection: {e}")
            self._connection = None
            return None

    def close_connection(self):
        """
        Closes the pyodbc connection if it is currently open.
        """
        if self._connection:
            self._connection.close()
            print("pyodbc Connection closed.")
            self._connection = None

    def get_sqlalchemy_engine(self) -> Engine:
        """
        Returns a SQLAlchemy engine connected to the SQL Server.

        If an engine already exists, it returns the existing one.
        Otherwise, it creates a new engine using the class's internal properties
        and the pyodbc driver.
        """
        if self._engine is None:
            try:
                # SQLAlchemy connection string for SQL Server with pyodbc
                # The format is 'mssql+pyodbc://user:password@server_name,port/database_name?driver=ODBC+Driver+Name'
                engine_url = (
                    f'mssql+pyodbc://{self.user}:{self.password}@'
                    f'{self.server},{self.port}/{self.database}?'
                    f'driver={self.odbc_driver.strip("{}").replace(" ", "+")}' # Remove braces and replace spaces with '+'
                )
                self._engine = create_engine(engine_url)
                print("SQLAlchemy Engine created successfully!")
            except Exception as e:
                print(f"Error creating SQLAlchemy Engine: {e}")
                self._engine = None
        return self._engine

    def close_sqlalchemy_engine(self):
        """
        Disposes of the SQLAlchemy engine if it exists.
        This closes all connections in the engine's connection pool.
        """
        if self._engine:
            self._engine.dispose()
            print("SQLAlchemy Engine disposed and connections closed.")
            self._engine = None

    def __enter__(self):
        """
        Context manager entry point for pyodbc connection.
        """
        return self.open_connection()

    def __exit__(self, exc_type, exc_val, exc_tb):
        """
        Context manager exit point for pyodbc connection.
        """
        self.close_connection()


# --- Example Usage ---
if __name__ == "__main__":
    # Example 1: Using open_connection and close_connection explicitly (pyodbc)
    print("--- Explicit pyodbc Connection Management ---")
    db_manager_explicit = SQLConnectionManager()
    connection = db_manager_explicit.open_connection()
    if connection:
        try:
            cursor = connection.cursor()
            cursor.execute("SELECT @@VERSION;")
            row = cursor.fetchone()
            if row:
                print(f"SQL Server Version (pyodbc): {row[0]}")
            else:
                print("No version information found (pyodbc).")
        except pyodbc.Error as e:
            print(f"Error executing query with pyodbc: {e}")
        finally:
            db_manager_explicit.close_connection()
    print("\n")

    # Example 2: Using the class as a context manager (pyodbc)
    print("--- pyodbc Context Manager Usage ---")
    with SQLConnectionManager() as connection:
        if connection:
            try:
                cursor = connection.cursor()
                cursor.execute("SELECT GETDATE();")
                row = cursor.fetchone()
                if row:
                    print(f"Current SQL Server Date/Time (pyodbc): {row[0]}")
                else:
                    print("No date/time information found (pyodbc).")
            except pyodbc.Error as e:
                print(f"Error executing query within pyodbc context manager: {e}")
        else:
            print("Failed to establish pyodbc connection within context manager.")
    print("\n")

    # Example 3: Using SQLAlchemy Engine
    print("--- SQLAlchemy Engine Usage ---")
    db_manager_engine = SQLConnectionManager()
    engine = db_manager_engine.get_sqlalchemy_engine()
    if engine:
        try:
            with engine.connect() as connection:
                result = connection.execute("SELECT @@SERVERNAME;").fetchone()
                if result:
                    print(f"Connected to SQL Server (SQLAlchemy): {result[0]}")
                else:
                    print("No server name found (SQLAlchemy).")
        except Exception as e:
            print(f"Error using SQLAlchemy engine: {e}")
        finally:
            db_manager_engine.close_sqlalchemy_engine() # Close the engine after use
    else:
        print("Failed to get SQLAlchemy Engine.")
    print("\n")

    # Example 4: Demonstrating engine reusability
    print("--- SQLAlchemy Engine Reusability ---")
    db_manager_reusable = SQLConnectionManager()
    engine1 = db_manager_reusable.get_sqlalchemy_engine()
    engine2 = db_manager_reusable.get_sqlalchemy_engine() # This should return the same engine object
    print(f"Are engine1 and engine2 the same object? {engine1 is engine2}")
    if engine1:
        db_manager_reusable.close_sqlalchemy_engine()
    print("\n")

