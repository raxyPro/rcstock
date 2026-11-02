"""
Breeze login diagnostic. Shows the raw ICICI response that the SDK hides.

    python breeze_check.py
"""
import json
import os
import sys
from urllib.parse import unquote

import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import envfile  # noqa: E402
envfile.load()                 # autotrader\.env first: its values win over SET / setx

key = os.environ.get("BREEZE_API_KEY", "").strip()
secret = os.environ.get("BREEZE_API_SECRET", "").strip()
token = os.environ.get("BREEZE_SESSION_TOKEN", "").strip()

print("API key     :", f"set ({len(key)} chars)" if key else "MISSING")
print("API secret  :", f"set ({len(secret)} chars)" if secret else "MISSING")
print("Session tok :", f"{token!r}" if token else "MISSING")
if not (key and token):
    sys.exit("Set the environment variables in THIS window first.")
if token != unquote(token):
    print("  ! token looks URL-encoded (has %xx) - use:", unquote(token))
if not token.isdigit():
    print("  ! session token is normally digits only - check what you copied")

try:
    ip = requests.get("https://api.ipify.org", timeout=10).text
    print("Public IP   :", ip, " <- must match the static IP registered with ICICI")
except Exception as e:  # noqa: BLE001
    print("Public IP   : could not check:", e)

r = requests.get("https://api.icicidirect.com/breezeapi/api/v1/customerdetails",
                 data=json.dumps({"SessionToken": token, "AppKey": key}, separators=(",", ":")),
                 headers={"Content-Type": "application/json"}, timeout=20)
print("HTTP status :", r.status_code)
print("Raw reply   :", r.text[:600])
