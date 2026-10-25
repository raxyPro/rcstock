# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------
"""
Refresh the daily ICICI Breeze session token in libs/ic/ic.config and check it works.

    runag ic-token 57353333          save today's token and open a session
    runag ic-token                   opens the ICICI login page, then asks you to paste the token
    runag ic-token <url>             a pasted redirect URL containing apisession=... also works
    runag ic-token --ac icRay 1234   the other account

The token is the 'apisession' value ICICI adds to the redirect URL after you log in.
It is valid for the day only; every script using Breeze (fut-deals, ic-oc, live-feed,
trade-sync ...) stops with 'STALE CONFIG ERROR' until it is refreshed.
"""
import argparse
import importlib.util
import json
import re
import webbrowser
from datetime import datetime
from urllib.parse import quote

IC_DIR = agent_env.LIBS_DIR / "ic"
CONFIG = IC_DIR / "ic.config"


def load_ic_key():
    spec = importlib.util.spec_from_file_location("ic_key", IC_DIR / "ic_key.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def extract_token(text):
    text = text.strip()
    m = re.search(r"apisession=(\w+)", text)
    return m.group(1) if m else text


def main():
    p = argparse.ArgumentParser(description="Refresh the daily ICICI Breeze session token")
    p.add_argument("token", nargs="?", help="API session token, or the redirect URL containing apisession=")
    p.add_argument("--ac", default="icRax", help="Account profile in ic_key.py (default icRax)")
    a = p.parse_args()

    ic_key = load_ic_key()
    if a.ac not in ic_key.BREEZE_CREDENTIALS:
        raise SystemExit(f"Unknown account '{a.ac}'. Known: {', '.join(ic_key.BREEZE_CREDENTIALS)}")

    token = a.token
    if not token:
        api_key = ic_key.BREEZE_CREDENTIALS[a.ac]["api_key"]
        url = f"https://api.icicidirect.com/apiuser/login?api_key={quote(api_key, safe='')}"
        print("Opening the ICICI Breeze login page. After logging in, copy the 'apisession' value")
        print("from the address bar (or the whole URL) and paste it here.\n")
        webbrowser.open(url)
        token = input("API session token: ")
    token = extract_token(token)
    if not token.isalnum():
        raise SystemExit(f"'{token}' doesn't look like a session token (expected digits/letters only)")

    cfg = json.loads(CONFIG.read_text())
    key = f"{a.ac}_breeze_id"
    entry = cfg.get(key, {})
    now = datetime.now()
    entry.update(key=token, date=now.strftime("%d-%b-%Y"), time=now.strftime("%H:%M"))
    cfg[key] = entry
    if isinstance(cfg.get("url"), str):
        cfg["url"] = re.sub(r"apisession=\w+", f"apisession={token}", cfg["url"])
    CONFIG.write_text(json.dumps(cfg, indent=4))
    print(f"Saved token for {a.ac} dated {entry['date']} in {CONFIG}")

    try:
        isec = ic_key.getBreezeKey(a.ac)
    except Exception as e:
        raise SystemExit(f"Token saved, but ICICI rejected it: {e}\n"
                         "Log in again and use the new apisession value.")
    who = ""
    try:
        info = (isec.get_customer_details(api_session=token) or {}).get("Success") or {}
        who = info.get("idirect_user_name") or info.get("idirect_userid") or ""
    except Exception:
        pass
    print(f"Breeze session OK{' - ' + who if who else ''}. Breeze scripts will work for the rest of today.")


if __name__ == "__main__":
    main()
