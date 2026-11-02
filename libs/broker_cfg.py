"""Broker profile configuration + daily session state (broker independent).

    broker.config        static profiles   {"ic-rax": {"broker": "breeze", "api_key": "${IC_RAX_API_KEY}", ...}}
    broker_session.json  daily state       {"ic-rax": {"token": "...", "date": "2026-10-30", ...}}

Values written as ${NAME} are resolved from environment variables, which srv_env
loads from rcstock/.env, libs/.env or ~/.rcstock.env.
"""
import json
import os
import re
from datetime import datetime
from pathlib import Path

LIBS_DIR = Path(__file__).resolve().parent
CONFIG_FILE = LIBS_DIR / "broker.config"
STATE_FILE = LIBS_DIR / "broker_session.json"

try:  # loads .env files into os.environ (same mechanism the other srv_* libs use)
    import srv_env  # noqa: F401
except Exception:  # pragma: no cover - srv_env missing is not fatal
    pass

_ENV_REF = re.compile(r"\$\{([A-Za-z0-9_]+)\}")


class BrokerConfigError(Exception):
    pass


def _resolve(value):
    if isinstance(value, str):
        return _ENV_REF.sub(lambda m: os.environ.get(m.group(1), ""), value)
    if isinstance(value, list):
        return [_resolve(v) for v in value]
    if isinstance(value, dict):
        return {k: _resolve(v) for k, v in value.items()}
    return value


def load_all(resolve=True):
    """All profiles (keys starting with '_' are comments and are skipped)."""
    if not CONFIG_FILE.exists():
        raise BrokerConfigError(f"Config file not found: {CONFIG_FILE}")
    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    data = {k: v for k, v in data.items() if not k.startswith("_")}
    return _resolve(data) if resolve else data


def resolve_name(name):
    """Accepts a profile key ('ic-rax') or a legacy name ('icRax'); returns the profile key."""
    profiles = load_all(resolve=False)
    if name in profiles:
        return name
    for key, p in profiles.items():
        if name in p.get("legacy_names", []):
            return key
    raise BrokerConfigError(
        f"Profile '{name}' not found in {CONFIG_FILE.name}. Available: {', '.join(profiles)}")


def get_profile(name, broker=None):
    key = resolve_name(name)
    p = load_all()[key]
    p["profile"] = key
    if broker and p.get("broker") != broker:
        raise BrokerConfigError(f"Profile '{key}' is broker '{p.get('broker')}', not '{broker}'.")
    return p


def list_profiles(broker=None):
    return [k for k, p in load_all(resolve=False).items() if broker is None or p.get("broker") == broker]


def mask(s, keep=3):
    s = str(s or "")
    return s[:keep] + "*" * max(0, len(s) - keep) if s else "(empty)"


# ---------------------------------------------------------------- session state
def _read_state():
    if not STATE_FILE.exists():
        return {}
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}


def save_session(profile, token, **extra):
    state = _read_state()
    now = datetime.now()
    state[profile] = {"token": str(token), "date": now.strftime("%Y-%m-%d"),
                      "time": now.strftime("%H:%M:%S"),
                      **{k: v for k, v in extra.items() if v is not None}}
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=4)
    return state[profile]


def session_valid(s, now=None):
    """A session is valid until its 'expires' time (ISO) if it has one, otherwise for the day it was saved."""
    if not s:
        return False
    now = now or datetime.now()
    if s.get("expires"):
        try:
            return now < datetime.fromisoformat(s["expires"])
        except ValueError:
            return False
    return s.get("date") == now.strftime("%Y-%m-%d")


def get_session(profile, today_only=True):
    """Returns the saved session dict, or None if missing / expired (today_only=False skips the check)."""
    s = _read_state().get(profile)
    if not s:
        return None
    if today_only and not session_valid(s):
        return None
    return s


def env_first(*names, default=""):
    """First non-empty environment variable among names."""
    for n in names:
        v = os.environ.get(n)
        if v:
            return v
    return default


def all_sessions():
    return _read_state()
