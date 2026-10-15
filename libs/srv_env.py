"""Load DB passwords and other secrets for the srv_* libraries from a .env file.

Looked up in order (first found wins per key; real environment variables always win):
  1. <rcstock>/.env          (next to the libs folder - local PC)
  2. <libs>/.env             (handy on the hosting server)
  3. ~/.rcstock.env
Keys used: DB_PASS (local MySQL), LIVE_DB_PASS (hosting MySQL)
"""
import os
from pathlib import Path

_LIBS = Path(__file__).resolve().parent
CANDIDATES = [_LIBS.parent / ".env", _LIBS / ".env", Path.home() / ".rcstock.env"]


def _load(path):
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())
    except OSError:
        pass


for _p in CANDIDATES:
    if _p.exists():
        _load(_p)


def get(key, default=""):
    val = os.environ.get(key, default)
    if not val:
        print(f"[srv_env] WARNING: {key} not set - add it to {CANDIDATES[0]}")
    return val
