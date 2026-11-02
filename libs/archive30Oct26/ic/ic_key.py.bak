import os
import json
import pickle
from datetime import datetime
from breeze_connect import BreezeConnect

# Central API Configuration - Keeps credentials clean and scannable
BREEZE_CREDENTIALS = {
    "icRax": {
        "api_key": "y6W095C7=29181$pJ480750n6`b1334z",
        "api_secret": "820E21)x636e422~9261L30e0~0s1kMB"
    },
    "icRay": {
        "api_key": "51+94N3MY669@)!r)6we89a^K8064=90",
        "api_secret": "90692553s53#13144lkIy63A36213`37"
    }
}

BASE_PATH = os.path.dirname(__file__)
CONFIG_FILE = os.path.join(BASE_PATH, 'ic.config')
USED_TOKEN_FILE = os.path.join(BASE_PATH, 'ic_used_token.json')

def load_json_file(file_path):
    """Safely loads a JSON file, returning an empty dict if missing or invalid."""
    if not os.path.exists(file_path):
        return {}
    try:
        with open(file_path, 'r') as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError):
        return {}

def save_json_file(file_path, data):
    """Safely writes a dictionary to a JSON file."""
    with open(file_path, 'w') as f:
        json.dump(data, f, indent=4)

def genSaveBreezeKey(ac, config_token):
    """Generates a fresh ICICI Breeze session, pickles the object, and logs the token."""
    if ac not in BREEZE_CREDENTIALS:
        raise ValueError(f"Account profile '{ac}' is not configured in credentials map.")
        
    creds = BREEZE_CREDENTIALS[ac]
    isec = BreezeConnect(api_key=creds["api_key"])
    
    try:
        print(f"Generating active session for {ac}...")
        isec.generate_session(api_secret=creds["api_secret"], session_token=config_token)
        
        # Serialize the session object
        key_file_path = os.path.join(BASE_PATH, f"{ac}breeze.key")
        with open(key_file_path, 'wb') as f:
            pickle.dump(isec, f)
            
        # Update our used token registry
        used_tokens = load_json_file(USED_TOKEN_FILE)
        used_tokens[ac] = {
            "token": config_token,
            "date": datetime.today().strftime('%Y-%m-%d')
        }
        save_json_file(USED_TOKEN_FILE, used_tokens)
        
        print(f"Session successfully generated and pickled for {ac}.")
        return isec

    except Exception as e:
        print(f"CRITICAL: Failed to generate Breeze session for {ac}.")
        print(f"Error Details: {e}")
        raise e

def getBreezeKey(ac):
    """
    Primary API entry point. Resolves state transitions automatically:
    1. Verifies token date freshness in config.
    2. Checks if the incoming config token matches the last successfully initialized token.
    3. Either deserializes the active pickle or forces a hot generation step.
    """
    # 1. Load configuration and pull the incoming token state
    config_data = load_json_file(CONFIG_FILE)
    config_key = f"{ac}_breeze_id"
    
    if config_key not in config_data:
        raise KeyError(f"Profile target '{config_key}' missing from 'ic.config'.")
        
    incoming_token = config_data[config_key]["key"]
    config_date_str = config_data[config_key]["date"]  # Format expected: "24-May-2026"
    
    # 2. Strict Date Validation Check
    try:
        config_date = datetime.strptime(config_date_str, "%d-%b-%Y").date()
    except ValueError:
        raise ValueError(f"Invalid date format in config for {ac}: '{config_date_str}'. Expected 'DD-MMM-YYYY'.")
        
    if config_date != datetime.today().date():
        raise PermissionError(
            f"STALE CONFIG ERROR: The token date in ic.config ({config_date_str}) "
            f"does not match today's date ({datetime.today().strftime('%d-%b-%Y')}). "
            f"Please refresh the session token manually."
        )

    # 3. Check against previously initialized token metadata
    used_tokens = load_json_file(USED_TOKEN_FILE)
    last_used_token = used_tokens.get(ac, {}).get("token")
    
    key_file_path = os.path.join(BASE_PATH, f"{ac}breeze.key")
    
    # 4. Routing logic: Do we reuse or regenerate?
    if incoming_token == last_used_token and os.path.exists(key_file_path):
        print(f"Token is identical for {ac}. Loading active pickle from disk.")
        try:
            with open(key_file_path, 'rb') as f:
                return pickle.load(f)
        except (pickle.PickleError, IOError, AttributeError):
            print("Pickle corrupted or structured changed. Falling back to hot initialization...")
            return genSaveBreezeKey(ac, incoming_token)
    else:
        # Token is fresh/unregistered; trigger explicit session build
        print(f"New or unregistered token detected for {ac} ({incoming_token}). Proceeding to register.")
        return genSaveBreezeKey(ac, incoming_token)
    
if __name__ == "__main__":
    # Test for standard workspace runtime execution execution
    try:
        # Simply call the gateway function directly
        breeze_session = getBreezeKey("icRax")
        
        # Verify connectivity state check
        print("Mnemonic Engine Check - Demat holdings confirmation:")
        print(breeze_session.get_demat_holdings())
        #learn how to get customer information 
        
    except (PermissionError, KeyError, ValueError) as config_err:
        print(f"Config Validation Failure: {config_err}")
    except Exception as general_err:
        print(f"Runtime Integration Failure: {general_err}")    



"""
old code
import os
def genSaveBreezeKey(ac):
    #load the key from ic.config
    key1=""
    path = os.path.dirname(__file__)
    with open(os.path.join(path, 'ic.config'), 'r') as file:
        lines = file.readlines()
        json_str = ''.join(lines)
        import json
        data = json.loads(json_str)
        key1=data[ac + "_breeze_id"]["key"]
    if key1=="":
        print("Key not found in config, cannot generate breeze key")
        return
    #this procedure generate and save the object to file
    path=os.path.dirname(__file__)
    token_file =  os.path.join(path, ac + 'breeze.token')
    if not os.path.exists(token_file):
        #print("Token file does not exist, creating new one")
        pass
    else:
        with open(token_file, 'r') as file:
            saved_token=file.read()
            print(saved_token)
            if saved_token==key1:
                print("Token is same, no need to update")
                return
    from breeze_connect import BreezeConnect
    print(ac)
    if ac=="icRax":
        isec = BreezeConnect(api_key="y6W095C7=29181$pJ480750n6`b1334z")
    if ac=="icRay":
        isec = BreezeConnect(api_key="51+94N3MY669@)!r)6we89a^K8064=90")
    try:
        if ac=="icRax":
            isec.generate_session(api_secret="820E21)x636e422~9261L30e0~0s1kMB",session_token=key1)
        if ac=="icRay":
            isec.generate_session(api_secret="90692553s53#13144lkIy63A36213`37",session_token=key1)
        print(isec)
        print("Success")
    except Exception as e:
        print("error1")
        print(e)
    finally:
        pass

    #Save the session to Pickle
    import pickle  
    path=os.path.dirname(__file__)  
    p2 = os.path.join(path, ac+'breeze.key')
    with open(p2, 'wb') as file:
        # A new file will be created
        pickle.dump(isec, file)

    
    with open(token_file, 'w') as file:
        file.write(key1)

    #dfpf=ss.readpf()
def usingLatestToken(ac):
    path=os.path.dirname(__file__)
    token_file =  os.path.join(path,  'ic_used_token')
    if not os.path.exists(token_file):
        print("Token file does not exist, error")
        return False
    with open(token_file, 'r') as file:
        token_str=file.read()
        token_dict=eval(token_str)
        saved_token=token_dict[ac]["token"]
        
def getBreezeKey(ac):
    import pickle
    path=os.path.dirname(__file__)
    p2 = os.path.join(path, ac+'breeze.key')
    file=open(p2, 'rb')
    # Call load method to deserialze
    isec = pickle.load(file)
    return isec

ic_used_token.json
{
    "icRax":{"token":"55726692","date":"2026-05-24"}
}
ic.config

{
"icRax_breeze_id":{"key":"55728147","date":"24-May-2026","time":"09:16","ip":"49.47.69.110","ip-date":"19-May-26"},
"url":"https://www.rcpro.in/app/ic.php?apisession=55728147"
}


ic.config
where i copy the token manuall and change the data
ic_used_token where the token to be saved afer getting the key

now from every program i will only call getBreezeKey

this proce will check if token is latest used if not then take the latest from ic.config and if ic.config does not have token for todays date then throw error
"""