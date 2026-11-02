"""
Where the Breeze login values come from, in this order (first one found wins, per variable):

  1. autotrader\\.env                  - the main settings file for all autotrade modules ("Save to .env" writes here)
  2. this process's environment      - SET in the same Command Prompt, or set before the app started
  3. Windows user variables          - registry HKCU\\Environment (setx, or System Properties > User variables)
  4. Windows system variables        - registry HKLM\\...\\Session Manager\\Environment
  5. terminal\\.env                   - the older terminal-only file
  6. key / secret saved with "Remember"

Reading the registry directly means a variable set with setx or System Properties is picked up even when the
app was started from a window that was opened before the variable was set (such windows never see it).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(1, str(Path(__file__).resolve().parents[1]))
import envfile  # noqa: E402  (autotrader\.env)

MAIN_ENV = envfile.MAIN_ENV

FIELDS = {"api_key": "BREEZE_API_KEY", "api_secret": "BREEZE_API_SECRET", "session_token": "BREEZE_SESSION_TOKEN"}
VARS = tuple(FIELDS.values())


def env_file_values(path: Path) -> dict[str, str]:
    """KEY=VALUE / SET KEY=VALUE lines from a .env file (only the BREEZE_* keys)."""
    out: dict[str, str] = {}
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith(("#", "::")) or line[:4].upper() == "REM ":
            continue
        if line[:4].upper() == "SET ":
            line = line[4:].strip()
        key, sep, val = line.partition("=")
        key, val = key.strip(), val.strip().strip('"')
        if sep and key in VARS and val:
            out[key] = val
    return out


def _registry(root_name: str, sub: str) -> dict[str, str]:
    if sys.platform != "win32":
        return {}
    try:
        import winreg
        root = getattr(winreg, root_name)
        out = {}
        with winreg.OpenKey(root, sub) as k:
            for name in VARS:
                try:
                    val, kind = winreg.QueryValueEx(k, name)
                except FileNotFoundError:
                    continue
                val = str(val).strip()
                if kind == winreg.REG_EXPAND_SZ:
                    val = os.path.expandvars(val)
                if val:
                    out[name] = val
        return out
    except OSError:
        return {}


def windows_user_vars() -> dict[str, str]:
    return _registry("HKEY_CURRENT_USER", r"Environment")


def windows_system_vars() -> dict[str, str]:
    return _registry("HKEY_LOCAL_MACHINE", r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment")


def resolve(env_path: Path, saved: dict | None = None) -> dict[str, tuple[str, str]]:
    """{field: (value, source)} - source is '' when nothing was found."""
    saved = saved or {}
    layers = [
        ("autotrade .env", {k: v for k, v in envfile.read().items() if k in VARS}),
        ("environment", {v: os.environ.get(v, "").strip() for v in VARS}),
        ("Windows user variable", windows_user_vars()),
        ("Windows system variable", windows_system_vars()),
        (".env", env_file_values(env_path)),
    ]
    out = {}
    for field, var in FIELDS.items():
        found = ("", "")
        for src, vals in layers:
            if vals.get(var):
                found = (vals[var], src)
                break
        if not found[0] and field != "session_token" and saved.get(field):
            found = (saved[field], "saved settings")
        out[field] = found
    return out


def save_env_file(values: dict[str, str], path: Path = MAIN_ENV) -> None:
    """Write BREEZE_* lines into autotrader\\.env, keeping every other line (DB, Dhan, comments ...)."""
    if Path(path) == MAIN_ENV or not Path(path).exists():
        envfile.update(values, MAIN_ENV)
        return
    lines = path.read_text(encoding="utf-8-sig").splitlines() if path.exists() else [
        "REM Breeze Terminal - read by app.py. Not in git (.env is in rcstock\\.gitignore).",
        "REM Windows environment variables BREEZE_* take priority over this file."]
    done, out = set(), []
    for line in lines:
        s = line.strip()
        bare = s[4:].strip() if s[:4].upper() == "SET " else s
        key = bare.partition("=")[0].strip()
        if key in values:
            out.append(f"SET {key}={values[key]}")
            done.add(key)
        else:
            out.append(line)
    out += [f"SET {k}={v}" for k, v in values.items() if k not in done]
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


def masked(v: str) -> str:
    return "" if not v else (v[:3] + "…" + v[-2:] if len(v) > 8 else "•" * len(v))
