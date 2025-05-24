import pandas as pd
def loadFile(file_path):
    
    try:
        df = pd.read_csv(file_path)
        #print(df.head(5))
        columns_to_convert = [col for col in df.columns if col not in ['date', 'symbol']]
    
        for col in columns_to_convert:
          try:
            df[col] = pd.to_numeric(df[col], errors='coerce')
          except Exception as e:
            print(f"Error converting column '{col}': {e}")
        df['date'] = pd.to_datetime(df['date'] + ', 2025', format='%dth %B, %Y', errors='coerce')
    
        print(df.columns.tolist())
        #print(df.dtypes) #check the data types of columns
        print("total no of record in file ",len(df)) #check the updated date column
        return df
    except FileNotFoundError:
        print(f"Error: File '{file_path}' not found.")
    except pd.errors.ParserError:
        print(f"Error: Could not parse the CSV file '{file_path}'. Please check its format.")
    except Exception as e:
        print(f"An unexpected error occurred: {e}")

