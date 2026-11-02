"""
ICICI Direct for the Trader and the dealer - through the shared broker library in rcstock\\libs.

    profile    IC_PROFILE in autotrader\\.env (default ic-rax): a profile in libs\\broker.config,
               whose api_key / api_secret are in libs\\.env
    login      once a day:  libs\\login.bat ic-rax   (or paste the token in the Trader, which runs the same login)
               -> today's session token in libs\\broker_session.json
    calls      srvBreeze.SrvBreeze(profile): every Breeze function, errors as BreezeError, short column names,
               trade calls blocked when allow_trading is false for the profile

Nothing about keys or tokens is kept in autotrade any more.
"""
from __future__ import annotations

import contextlib
import io
import re
import sys
from pathlib import Path

AUTOTRADE = Path(__file__).resolve().parents[1]
LIBS_DIR = AUTOTRADE.parent / "libs"
if str(LIBS_DIR) not in sys.path:
    sys.path.insert(0, str(LIBS_DIR))

from tdef.db import setting  # noqa: E402


class IcSetupError(RuntimeError):
    """libs is missing, or the profile is not in libs\\broker.config."""


def _libs():
    try:
        import broker_cfg  # noqa: F401  (loads rcstock\\.env and libs\\.env)
        import srvBreeze  # noqa: F401
    except ImportError as e:
        raise IcSetupError(f"the broker library is not in {LIBS_DIR} ({e})") from e
    return sys.modules["broker_cfg"], sys.modules["srvBreeze"]


def profile_name() -> str:
    return setting("IC_PROFILE", "ic-rax")


def profile(name: str | None = None) -> str:
    """The broker.config key of a profile (default IC_PROFILE; a legacy name like icRax works too)."""
    cfg, _ = _libs()
    try:
        return cfg.resolve_name(name or profile_name())
    except cfg.BrokerConfigError as e:
        raise IcSetupError(str(e)) from e


def session_token(name: str | None = None) -> str:
    """Today's session token for the profile ('' if nobody has logged in today)."""
    cfg, _ = _libs()
    s = cfg.get_session(profile(name))
    return str(s["token"]) if s else ""


def mask(v: str) -> str:
    v = str(v or "")
    return "…" + v[-3:] if len(v) > 4 else "•" * len(v)


def info(name: str | None = None) -> dict:
    """For the Trader's ICICI box: profile, keys, trading switch, today's login, login link."""
    try:
        cfg, sb = _libs()
        key = profile(name)
        p = cfg.get_profile(key, "breeze")
        s = cfg.get_session(key) or {}
        last = cfg.all_sessions().get(key, {})
        return {"ok": True, "profile": key, "name": p.get("name", ""), "keys_ok": bool(p.get("api_key") and p.get("api_secret")),
                "allow_trading": bool(p.get("allow_trading")), "logged_in": bool(s),
                "login_time": s.get("time", ""), "client_code": s.get("client_code", ""), "token": mask(s.get("token", "")),
                "last_login": last.get("date", ""), "login_url": sb.login_url(key) if p.get("api_key") else "",
                "profiles": cfg.list_profiles("breeze")}
    except Exception as e:  # noqa: BLE001  (shown in the Trader, never fatal)
        return {"ok": False, "error": str(e), "profile": name or profile_name()}


def all_info() -> list[dict]:
    """info() for every ICICI (breeze) profile in libs\\broker.config."""
    cfg, _ = _libs()
    return [info(p) for p in cfg.list_profiles("breeze")]


def extract_token(text: str) -> str:
    m = re.search(r"apisession=([A-Za-z0-9]+)", text or "")
    if m:
        return m.group(1)
    t = (text or "").strip()
    return t if re.fullmatch(r"[A-Za-z0-9]{4,40}", t) else ""


def register_token(text: str, name: str | None = None) -> tuple[bool, str]:
    """Today's token (or the redirect URL with apisession=...) -> libs login: checks it with ICICI and saves it in
    broker_session.json, exactly like  login.bat <profile> <token>.  Returns (ok, what the login said)."""
    token = extract_token(text)
    if not token:
        return False, "that does not look like a session token (digits/letters, or the URL with apisession=...)"
    _libs()
    import login  # libs\\login.py
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        ok = login.login_breeze(profile(name), token)
    lines = [l.strip() for l in out.getvalue().splitlines() if l.strip() and not l.strip().startswith("===")]
    msg = next((l for l in reversed(lines) if l.startswith(("Logged in", "ERROR"))), lines[-1] if lines else "")
    return bool(ok), msg
