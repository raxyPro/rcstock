import requests


"""
This is curl statement 
https://kite.trade/docs/connect/v3/market-quotes/
curl "https://api.kite.trade/instruments" \
    -H "X-Kite-Version: 3" \
  -H "Authorization: token api_key:access_token"
"""

head= {'X-Kite-Version': '3', 'Authorization': 'raL1hdWROInUYb4cGb76bkWgBfaBB52M api_key:v48my3pvch1bx0zi'}


#u="https://kite.trade/docs/connect/v3/market-quotes/"
u="https://api.kite.trade/quote?i=NSE:INFY"

r = requests.get(u,headers=head)
print(r.text)

