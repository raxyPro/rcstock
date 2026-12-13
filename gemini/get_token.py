"""
get_token.py
Generates a daily Zerodha Kite Connect access_token and saves it to the local .env file.

Usage:
    python get_token.py             # opens login URL in browser and prompts for redirect URL or request_token
    python get_token.py --no-open   # prints login URL without opening browser
"""

import os
import sys
import webbrowser
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse

from dotenv import find_dotenv, load_dotenv, set_key
from kiteconnect import KiteConnect

try:
    from zoneinfo import ZoneInfo
    IST = ZoneInfo("Asia/Kolkata")
except Exception:
    IST = timezone(timedelta(hours=5, minutes=30), "IST")

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_PATH = find_dotenv(usecwd=True) or os.path.join(SCRIPT_DIR, ".env")
load_dotenv(ENV_PATH, override=True)

API_KEY = os.getenv("KITE_API_KEY", "hb4rrbxswkiygmqu").strip()
API_SECRET = os.getenv("KITE_API_SECRET", "orriurnjmnkpuji167xuc7oqzrr3iqzk").strip()


def extract_request_token(raw_input: str) -> str:
    """Accepts either a raw request_token or the full redirected callback URL."""
    val = raw_input.strip()
    if val.startswith("http://") or val.startswith("https://") or "request_token=" in val:
        parsed = urlparse(val)
        qs = parse_qs(parsed.query)
        if "request_token" in qs and qs["request_token"]:
            return qs["request_token"][0].strip()
    return val


def main() -> None:
    if not API_KEY or not API_SECRET:
        print("ERROR: KITE_API_KEY and KITE_API_SECRET must be configured in .env")
        sys.exit(1)

    kite = KiteConnect(api_key=API_KEY)
    login_url = kite.login_url()
    print(f"Target .env : {ENV_PATH}")
    print(f"Login URL   : {login_url}")

    if "--no-open" not in sys.argv:
        try:
            webbrowser.open(login_url)
        except Exception:
            pass

    raw = input("\nPaste redirected URL (or request_token): ")
    req_token = extract_request_token(raw)
    if not req_token:
        print("ERROR: Empty request_token. Aborting.")
        sys.exit(1)

    try:
        data = kite.generate_session(req_token, api_secret=API_SECRET)
    except Exception as e:
        print(f"ERROR generating session: {type(e).__name__}: {e}")
        sys.exit(1)

    if not os.path.exists(ENV_PATH):
        open(ENV_PATH, "a", encoding="utf-8").close()

    today_ist = datetime.now(IST).strftime("%Y-%m-%d %H:%M IST")
    set_key(ENV_PATH, "KITE_API_KEY", API_KEY, quote_mode="never")
    set_key(ENV_PATH, "KITE_API_SECRET", API_SECRET, quote_mode="never")
    set_key(ENV_PATH, "KITE_ACCESS_TOKEN", data["access_token"], quote_mode="never")
    set_key(ENV_PATH, "KITE_TOKEN_UPDATED", today_ist, quote_mode="never")

    print(f"\nSaved to {ENV_PATH} | user: {data.get('user_id')} | updated: {today_ist}")


if __name__ == "__main__":
    main()