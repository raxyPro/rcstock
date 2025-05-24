import pandas as pd
import pyodbc

# SQL Server Connection Details
server = '204.12.203.69'  # e.g., 'localhost\SQLEXPRESS'
port = '10433'  # Specify the port
database = 'rcpro'
username = 'sa'
password = '512'




# Establish connection
conn_str = f'DRIVER={{SQL Server}};SERVER={server},{port};DATABASE={database};UID={username};PWD={password}'
conn = pyodbc.connect(conn_str)
cursor = conn.cursor()

print("Connection established successfully!")
#exit(1)

# Load CSV File
csv_file = r'C:\Users\Hp\Downloads\BhavCopy_NSE_FO_0_0_0_20250228_F_0000.csv'
df = pd.read_csv(csv_file)

# Remove the 'ID' column from insertion (since it is auto-increment)
columns = [col for col in df.columns if col.lower() != 'id']

print("cleaning the data")
# Clean Data: Convert numeric fields and handle NaNs
for col in df.columns:
    if df[col].dtype == 'float64' or df[col].dtype == 'int64':
        df[col] = pd.to_numeric(df[col], errors='coerce')  # Convert invalid numbers to NaN
        df[col] = df[col].fillna(0)  # Replace NaNs with 0 (or use NULL handling)

# Generate INSERT query dynamically
placeholders = ", ".join(["?" for _ in columns])
columns_str = ", ".join([f"[{col}]" for col in columns])
insert_query = f"INSERT INTO tblfo ({columns_str}) VALUES ({placeholders})"
print(insert_query)

# Insert Data
for index, row in df.iterrows():
    values = tuple(row[col] for col in columns)
    
    try:
        cursor.execute(insert_query, values)
    except Exception as e:
        print(values)
        print(f"Error inserting row {index}: {e}")
        exit(1)
        #conn.rollback()
exit(1)
conn.commit()
print("Data uploaded successfully!")

# Close connection
cursor.close()
conn.close()
