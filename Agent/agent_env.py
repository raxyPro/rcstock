"""Shared bootstrap for every Agent script.

- loads Agent/.env into os.environ (no external dependency)
- makes rcstock/libs (srv_*) and rcstock/libs/dhan importable
- exposes standard folders: AGENT_DIR, RCSTOCK_DIR, LIBS_DIR, OUTPUT_DIR, LOG_DIR, TEMP_DIR

Usage:  import agent_env;  agent_env.get("DB_PASS");  agent_env.OUTPUT_DIR / "file.csv"
"""
import os
import sys
from pathlib import Path

AGENT_DIR = Path(__file__).resolve().parent
RCSTOCK_DIR = AGENT_DIR.parent
LIBS_DIR = RCSTOCK_DIR / "libs"
OUTPUT_DIR = AGENT_DIR / "output"
LOG_DIR = AGENT_DIR / "logs"
TEMP_DIR = AGENT_DIR / "temp"
ENV_FILE = AGENT_DIR / ".env"

for _d in (OUTPUT_DIR, LOG_DIR, TEMP_DIR):
    _d.mkdir(exist_ok=True)

# appended (not prepended) so an existing PYTHONPATH still wins
for _p in (LIBS_DIR, LIBS_DIR / "dhan"):
    if _p.is_dir() and str(_p) not in sys.path:
        sys.path.append(str(_p))


def load_env(path=ENV_FILE):
    if not Path(path).exists():
        return
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())


def get(key, default=None, required=False):
    val = os.environ.get(key, default)
    if required and not val:
        raise RuntimeError(f"Missing {key} - add it to {ENV_FILE}")
    return val


load_env()
