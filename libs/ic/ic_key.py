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
    token_file =  os.path.join(path, ac + 'breeze.token')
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
def getBreezeKey(ac):
    import pickle
    path=os.path.dirname(__file__)
    p2 = os.path.join(path, ac+'breeze.key')
    file=open(p2, 'rb')
    # Call load method to deserialze
    isec = pickle.load(file)
    return isec

