import json 
pf = { "cars": [{"model": "BMW 230", "mpg": 27.5}, \
            {"model": "Ford Edge", "mpg": 24.1}] }

#print(json.dump(pf))
#print(pf)

data = {}
data.append = "{"model": "BMW 230", "mpg": 27.5}'

json_data = json.dumps(data)
print(json_data)