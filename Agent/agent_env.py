"""Load Agent/.env into os.environ (no external dependency). Usage: import agent_env; agent_env.get("DB_PASS")"""
import os
from pathlib import Path

ENV_FILE = Path(__file__).resolve().parent / ".env"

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
