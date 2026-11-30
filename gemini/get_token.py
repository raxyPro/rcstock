# get_token.py
import os
from kiteconnect import KiteConnect
from dotenv import set_key

API_KEY = "hb4rrbxswkiygmqu"
API_SECRET = "orriurnjmnkpuji167xuc7oqzrr3iqzk"
ENV = r"C:\Users\Hp\Dropbox\AppDev\rcstock\gemini\.env"   # same folder as the bot

kite = KiteConnect(api_key=API_KEY)
print("Login:", kite.login_url())
req = input("request_token: ").strip()
data = kite.generate_session(req, api_secret=API_SECRET)

set_key(ENV, "KITE_API_KEY", API_KEY, quote_mode="never")
set_key(ENV, "KITE_ACCESS_TOKEN", data["access_token"], quote_mode="never")
print("Saved to", ENV, "| user:", data["user_id"])