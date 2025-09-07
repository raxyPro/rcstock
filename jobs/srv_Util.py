#Utility functions
import json
import os
from datetime import date, datetime
import pandas as pd  # Import Pandas for type checking

SAVE_DIR = r"C:\Users\Hp\Dropbox\AppDev\rcpro.in\app"
#print(os.getcwd())

        
def outFile(fl):
    p='C:\\Users\\Hp\\Dropbox\\AppDev\\pyStock\\tmpFiles\\'
    return f"{p}{fl}"


def renamefiles():
    import os
    directory = r"C:\Users\Hp\OneDrive\nseZips\yahoo"
    for filename in os.listdir(directory):
        if os.path.isfile(os.path.join(directory, filename)):
            name, ext = os.path.splitext(filename)
            new_filename = f"{name}-d{ext}"
            os.rename(os.path.join(directory, filename), os.path.join(directory, new_filename))
            print(f"Renamed {filename} to {new_filename}")

def unzipFiles():
    import zipfile
    p=r"C:\Users\Hp\OneDrive\nseZips\2024\zips"
    for filename in os.listdir(p):        
        if filename.endswith(".zip"):
            file_path = os.path.join(p, filename)
            with zipfile.ZipFile(file_path, 'r') as zip_ref:
                zip_ref.extractall(os.path.dirname(p))
                print(f"Unzipped {filename}")

def propercase(s):
    if s is not None:
        return ' '.join(word.capitalize() for word in s.split())

def changeStockName():
    import pystock_conf as pc
    res,df=pc.getDF("select id,sname,iname from tblstockmaster")
    for i in range(len(df)):
        stk=df.iloc[i]
        id=stk['id']
        sname=stk['sname']
        iname=stk['iname']
        #print(sname,iname)
        if iname is not None:
            new_name=propercase(iname)
            sql=f"update tblstockmaster set sname='{new_name}' where id={id}"
            pc.exeSQL(sql)
            print("Updated",sname,"to ", new_name)



# Define the directory path

def default_serializer(obj):
    """Custom JSON serializer for unsupported types."""
    if isinstance(obj, (datetime, date)):
        return obj.isoformat()
    elif isinstance(obj, pd.DataFrame):
        return obj.to_dict(orient="records")  # Convert DataFrame to list of dictionaries
    raise TypeError(f"Type {type(obj)} not serializable")

def save_dict_to_file(data: dict, filename: str):
    """Saves a dictionary to a file in JSON format."""
    filepath = os.path.join(SAVE_DIR, filename)
    try:
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4, default=default_serializer)
        print(f"✅ Dictionary saved successfully to {filepath}")
    except Exception as e:
        print(f"❌ Error saving dictionary: {e}")

def load_dict_from_file(filename: str) -> dict:
    """Loads a dictionary from a JSON file."""
    filepath = os.path.join(SAVE_DIR, filename)
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
        print(f"✅ Dictionary loaded successfully from {filepath}")
        return data
    except Exception as e:
        print(f"❌ Error loading dictionary: {e}")
        return {}


# Example Usage
if __name__ == "__main__":
    sample_data = {"sym": "NIFTY", "expdt": "27-Mar-25"}
    filename = "sample_data.json"

    # Save the dictionary
    save_dict_to_file(sample_data, filename)

    # Load the dictionary
    loaded_data = load_dict_from_file(filename)
    print(loaded_data)  # Output the loaded dictionary
