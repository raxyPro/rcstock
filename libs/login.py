"""Daily broker login.   Usage (normally via login.bat):

    login.bat list                   show every profile, keys ok/missing and session status
    login.bat <profile>              log in   (ic-rax, dhan-rax, zerodha-rax, ...)
    login.bat <profile> test         check the session works with live read-only API calls
    login.bat all | breeze | dhan | zerodha  [test]     log in / test a group of profiles

  ICICI Breeze   login.bat ic-rax             opens ICICI login, paste redirect URL (...apisession=) or token
                 login.bat ic-rax 55728147    register a token you already have          (valid: today)
  Dhan           login.bat dhan-rax           paste a new access token from web.dhan.co (Enter = keep current)
                 login.bat dhan-rax renew     renew the current token before it expires
                 login.bat dhan-rax <token>   register a token                (valid: until token expiry)
  Zerodha        login.bat zerodha-rax        opens Kite login, paste redirect URL (...request_token=)
                 login.bat zerodha-rax <request_token>                        (valid: until 6 AM next day)
  Yahoo          no login needed;  login.bat yahoo test   checks Yahoo Finance is reachable
"""
import re
import sys
import time
import webbrowser
from datetime import datetime, timedelta

import broker_cfg

BROKERS = ("breeze", "dhan", "zerodha", "yahoo")


def extract_token(text):
    """Breeze: accepts the full redirect URL (...?apisession=55728147) or just the number."""
    text = (text or "").strip()
    m = re.search(r"apisession=([A-Za-z0-9]+)", text)
    if m:
        return m.group(1)
    return text if re.fullmatch(r"[A-Za-z0-9]+", text) else ""


def header(cfg, what=""):
    print(f"\n=== {what}{cfg['profile']}  ({cfg.get('name', '')})")


def keys_ok(cfg):
    b = cfg.get("broker")
    if b == "dhan":
        return bool(cfg.get("client_id"))
    if b == "yahoo":
        return True
    return bool(cfg.get("api_key") and cfg.get("api_secret"))


# =========================================================================== Breeze
def login_breeze(profile, arg=None):
    import srvBreeze
    cfg = broker_cfg.get_profile(profile, "breeze")
    profile = cfg["profile"]
    header(cfg)
    if not keys_ok(cfg):
        print(f"  ERROR: api_key / api_secret not set. Add them to libs\\.env (names in broker.config for '{profile}').")
        return False
    token = extract_token(arg) if arg else None
    if not token:
        url = srvBreeze.login_url(profile)
        print("  Opening ICICI login page in your browser...")
        print(f"  {url}")
        webbrowser.open(url)
        print("  After login you are sent to the redirect page (…?apisession=XXXXXXXX).")
        token = extract_token(input("  Paste the redirect URL or the session token: "))
        if not token:
            print("  ERROR: no session token found in what was pasted.")
            return False

    print(f"  Creating session with token {token} (loading Breeze SDK, may take a few seconds)...")
    try:
        isec = srvBreeze.connect(profile, token)
        cd = isec.get_customer_details(api_session=token)
    except Exception as e:
        print(f"  ERROR: login failed - {e}")
        return False
    info = (cd or {}).get("Success") or {}
    if not info:
        print(f"  ERROR: Breeze did not accept the token - {(cd or {}).get('Error')}")
        return False
    broker_cfg.save_session(profile, token, client_code=info.get("idirect_userid", ""),
                            client_name=info.get("idirect_user_name", ""))
    srvBreeze._SESSIONS.pop(profile, None)
    print(f"  Logged in: {profile}  user={info.get('idirect_userid', '')}  name={info.get('idirect_user_name', '')}")
    print(f"  Session saved to {broker_cfg.STATE_FILE.name} for {datetime.now():%d-%b-%Y}")
    return True


# =========================================================================== Dhan
def _dhan_token_from(resp):
    if not isinstance(resp, dict):
        return None
    for k in ("accessToken", "access_token", "token"):
        if resp.get(k):
            return resp[k]
    return _dhan_token_from(resp.get("data")) if isinstance(resp.get("data"), dict) else None


def login_dhan(profile, arg=None):
    import srvDhan
    cfg = broker_cfg.get_profile(profile, "dhan")
    profile = cfg["profile"]
    header(cfg)
    if not keys_ok(cfg):
        print(f"  ERROR: client_id not set. Add DHAN_..._CLIENT_ID to libs\\.env (see broker.config '{profile}').")
        return False

    token = None
    cur, src = srvDhan.current_token(profile)
    if arg and arg.lower() == "renew":
        if not cur:
            print("  ERROR: no valid token to renew - paste a new one:  login.bat " + profile)
            return False
        try:
            from dhanhq import DhanLogin
            token = _dhan_token_from(DhanLogin(str(cfg["client_id"])).renew_token(cur))
        except Exception as e:
            print(f"  ERROR: renew failed - {e}")
            return False
        if not token:
            print("  ERROR: Dhan did not return a new token.")
            return False
    elif arg:
        token = arg.strip()
    elif cfg.get("app_id") and cfg.get("app_secret"):
        try:
            from dhanhq import DhanLogin
            dl = DhanLogin(str(cfg["client_id"]))
            dl.generate_login_session(cfg["app_id"], cfg["app_secret"])   # opens the browser
            raw = input("  After login paste the redirect URL (or tokenId): ").strip()
            m = re.search(r"tokenId=([^&\s]+)", raw)
            token = _dhan_token_from(dl.consume_token_id(m.group(1) if m else raw, cfg["app_id"], cfg["app_secret"]))
        except Exception as e:
            print(f"  ERROR: Dhan API-key login failed - {e}")
            return False
    else:
        if cur:
            exp = srvDhan.token_expiry(cur)
            print(f"  Current token ({src}) valid until {exp:%d-%b-%Y %H:%M}" if exp else f"  Current token ({src}) found")
        print(f"  Get a new access token at {srvDhan.TOKEN_PAGE}  (Profile > DhanHQ Trading APIs)")
        webbrowser.open(srvDhan.TOKEN_PAGE)
        token = input("  Paste the new access token (Enter = keep current): ").strip() or cur
    if not token:
        print("  ERROR: no access token.")
        return False

    try:
        res = srvDhan.connect(profile, token).get_fund_limits()
    except Exception as e:
        print(f"  ERROR: Dhan check failed - {e}")
        return False
    if not isinstance(res, dict) or res.get("status") != "success":
        print(f"  ERROR: Dhan did not accept the token - {(res or {}).get('remarks', res)}")
        return False
    data = res.get("data") or {}
    fl = {srvDhan.COLMAP.get(k, k): v for k, v in data.items()} if isinstance(data, dict) else {}
    s = srvDhan.save_token(profile, token)
    srvDhan._SESSIONS.pop(profile, None)
    print(f"  Logged in: {profile}  client={cfg.get('client_id')}  available={fl.get('avl_bal', '?')}")
    print(f"  Token valid until {s['expires'].replace('T', ' ')}  (saved to {broker_cfg.STATE_FILE.name})")
    return True


# =========================================================================== Zerodha
def login_zerodha(profile, arg=None):
    import srvZerodha
    cfg = broker_cfg.get_profile(profile, "zerodha")
    profile = cfg["profile"]
    header(cfg)
    if not keys_ok(cfg):
        print(f"  ERROR: api_key / api_secret not set. Add them to libs\\.env (names in broker.config for '{profile}').")
        return False
    rt = srvZerodha.extract_request_token(arg) if arg else None
    if not rt:
        url = srvZerodha.login_url(profile)
        print("  Opening Kite login page in your browser...")
        print(f"  {url}")
        webbrowser.open(url)
        print("  After login you are sent to your app's redirect URL (…request_token=XXXX).")
        rt = srvZerodha.extract_request_token(input("  Paste the redirect URL or request_token: "))
    if not rt:
        print("  ERROR: no request_token.")
        return False
    try:
        kite = srvZerodha.new_kite(profile)
        data = kite.generate_session(rt, api_secret=cfg["api_secret"])
    except Exception as e:
        print(f"  ERROR: Kite login failed - {e}")
        return False
    s = srvZerodha.save_token(profile, data["access_token"], data.get("user_id", ""), data.get("user_name", ""))
    srvZerodha._SESSIONS.pop(profile, None)
    print(f"  Logged in: {profile}  user={data.get('user_id', '')}  name={data.get('user_name', '')}")
    print(f"  Session valid until {s['expires'].replace('T', ' ')}  (saved to {broker_cfg.STATE_FILE.name}"
          + (f" and {s['shared_with']})" if s.get("shared_with") else ")"))
    return True


# =========================================================================== Yahoo
def login_yahoo(profile, arg=None):
    cfg = broker_cfg.get_profile(profile, "yahoo")
    header(cfg)
    print("  Yahoo Finance needs no login. Checking it is reachable...")
    return test_profile(cfg["profile"])


# =========================================================================== tests
def _line(ok, msg):
    print(f"  [{'PASS' if ok else 'FAIL'}] {msg}")
    return ok


def _run_checks(svc, checks):
    ok_all = True
    for name, fn, show in checks:
        try:
            t0 = time.time()
            r = fn(svc)
            _line(True, f"{name:<17} {show(r)}  ({time.time() - t0:.2f}s)")
        except Exception as e:
            ok_all = False
            _line(False, f"{name:<17} {type(e).__name__}: {e}")
    return ok_all


def _rows(r):
    return f"{len(r)} rows" if hasattr(r, "__len__") else str(r)


def test_profile(profile):
    """Keys -> valid session -> live read-only API calls. No login, no orders."""
    cfg = broker_cfg.get_profile(profile)
    profile, broker = cfg["profile"], cfg.get("broker")
    header(cfg, "TEST ")
    if not _line(keys_ok(cfg), "keys set in .env"):
        return False

    if broker == "yahoo":
        import srvYahoo
        y = srvYahoo.SrvYahoo(profile)
        checks = [
            ("quotes NIFTY+RELIANCE", lambda y: y.quotes(["NIFTY", "RELIANCE"]),
             lambda r: ", ".join(f"{s}={v}" for s, v in zip(r["symbol"], r.get("ltp", [])))),
            ("history RELIANCE 5d", lambda y: y.history(symbol="RELIANCE", period="5d"), _rows),
            ("fundamentals TCS", lambda y: y.fundamentals("TCS"),
             lambda r: f"pe={r.get('pe')} pb={r.get('pb')} roe={r.get('roe')}"),
        ]
        ok_all = _run_checks(y, checks)
        print(f"  RESULT: {profile} is {'WORKING' if ok_all else 'NOT WORKING'}  (read-only)")
        return ok_all

    if broker == "breeze":
        import srvBreeze as mod
        s = broker_cfg.get_session(profile)
        tok, src = (s["token"], "login") if s else (None, None)
    elif broker == "dhan":
        import srvDhan as mod
        tok, src = mod.current_token(profile)
    else:
        import srvZerodha as mod
        tok, src = mod.current_token(profile)
    if not tok:
        last = broker_cfg.all_sessions().get(profile, {})
        _line(False, f"valid session (last login: {last.get('date', 'never')}) -> run  login.bat {profile}")
        return False
    s = broker_cfg.all_sessions().get(profile, {})
    until = s.get("expires", "").replace("T", " ") if src == "login" else ""
    _line(True, f"session from {src}" + (f", valid until {until}" if until else "")
          + f" (token {broker_cfg.mask(tok)})")

    try:
        t0 = time.time()
        svc = mod.SERVICE(profile)
        {"breeze": lambda: svc.isec, "dhan": lambda: svc.dhan, "zerodha": lambda: svc.kite}[broker]()
        _line(True, f"session created ({time.time() - t0:.1f}s, includes SDK load)")
    except Exception as e:
        return _line(False, f"session create failed - {e}  -> run  login.bat {profile}")

    today = datetime.now().strftime("%Y-%m-%d")
    if broker == "breeze":
        checks = [
            ("customer_details", lambda b: b.customer_details(),
             lambda r: f"user={r.get('idirect_userid', '')} name={r.get('idirect_user_name', '')}"),
            ("funds", lambda b: b.funds(), lambda r: f"bank balance={r.get('total_bank_balance', '?')}"),
            ("quotes NIFTY", lambda b: b.cash_quote("NIFTY"), lambda r: f"ltp={r['ltp'].iloc[0] if len(r) else '?'}"),
        ]
    elif broker == "dhan":
        checks = [
            ("fund_limits", lambda d: d.fund_limits(), lambda r: f"available={r.get('avl_bal', '?')}"),
            ("positions", lambda d: d.positions(), _rows),
            ("order_list", lambda d: d.order_list(), _rows),
            ("ltp NIFTY", lambda d: d.ltp(securities={"IDX_I": [13]}),
             lambda r: f"ltp={r['ltp'].iloc[0] if len(r) and 'ltp' in r else '?'}"),
        ]
    else:
        checks = [
            ("user_profile", lambda z: z.user_profile(), lambda r: f"user={r.get('user_id', '')} name={r.get('user_name', '')}"),
            ("margins equity", lambda z: z.margins(segment="equity"),
             lambda r: f"net={r.get('net', '?')}"),
            ("positions", lambda z: z.positions(), _rows),
            ("ltp NIFTY 50", lambda z: z.ltp(instruments="NSE:NIFTY 50"),
             lambda r: f"ltp={r['ltp'].iloc[0] if len(r) else '?'}"),
        ]
    ok_all = _run_checks(svc, checks)
    print(f"  RESULT: {profile} is {'WORKING' if ok_all else 'NOT WORKING'}"
          f"  (trading {'on' if cfg.get('allow_trading') else 'off'})")
    return ok_all


# =========================================================================== list / main
def session_status(k, p):
    b = p.get("broker")
    if b == "yahoo":
        return "no login needed"
    try:
        if b == "dhan":
            import srvDhan
            tok, src = srvDhan.current_token(k)
            if tok:
                exp = srvDhan.token_expiry(tok)
                return f"valid ({src}) until {exp:%d-%b %H:%M}" if exp else f"valid ({src})"
            return "no valid token"
        if b == "zerodha":
            import srvZerodha
            tok, src = srvZerodha.current_token(k)
            if tok:
                return f"valid ({src}) until 06:00"
    except Exception as e:
        return f"error: {e}"
    s = broker_cfg.all_sessions().get(k, {})
    if broker_cfg.session_valid(s):
        return f"logged in {s.get('date', '')} {s.get('time', '')} ({s.get('client_code', '')})"
    return f"not logged in (last {s.get('date', '-')})"


def show_list():
    print(f"{'profile':<14}{'broker':<9}{'trading':<9}{'keys':<9}session")
    for k, p in broker_cfg.load_all().items():
        p["profile"] = k
        print(f"{k:<14}{p.get('broker', ''):<9}{'on' if p.get('allow_trading') else 'off':<9}"
              f"{'ok' if keys_ok(p) else 'MISSING':<9}{session_status(k, p)}")


LOGIN = {"breeze": login_breeze, "dhan": login_dhan, "zerodha": login_zerodha, "yahoo": login_yahoo}


def main(argv):
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__)
        show_list()
        return 1
    target = argv[0]
    arg = argv[1] if len(argv) > 1 else None
    test = bool(arg) and arg.lower() in ("test", "check")

    if target == "list":
        show_list()
        return 0
    try:
        if target in ("all",) + BROKERS:
            profiles = broker_cfg.list_profiles(None if target == "all" else target)
            results = {}
            for p in profiles:
                b = broker_cfg.get_profile(p).get("broker")
                results[p] = test_profile(p) if test else LOGIN.get(b, lambda *_: False)(p)
            print("\nSummary: " + ", ".join(f"{p}={'OK' if ok else 'FAILED'}" for p, ok in results.items()))
            return 0 if all(results.values()) else 2

        cfg = broker_cfg.get_profile(target)
        if test:
            return 0 if test_profile(cfg["profile"]) else 2
        fn = LOGIN.get(cfg.get("broker"))
        if not fn:
            print(f"Login for broker '{cfg.get('broker')}' is not implemented.")
            return 3
        return 0 if fn(cfg["profile"], arg) else 2
    except broker_cfg.BrokerConfigError as e:
        print(f"ERROR: {e}")
        return 4


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
