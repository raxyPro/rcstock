"""folio settings. The database login comes from market/.env (same rcstock database);
folio's own options (mail, ports) come from folio/.env (see .env.example)."""
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
MARKET_DIR = Path(os.environ.get("MARKET_DIR", BASE_DIR.parent / "market")).resolve()
ENV_FILE = BASE_DIR / ".env"


def _load_env(path=ENV_FILE):
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


_load_env()

if not (MARKET_DIR / "db" / "conn.py").exists():
    sys.exit(f"folio sits on the market module, but {MARKET_DIR} has no db/conn.py. "
             "Keep folio next to market (rcstock/folio + rcstock/market) or set MARKET_DIR in folio/.env.")
# market's modules (settings, db.conn) are imported as-is, so both use one database login
sys.path.insert(0, str(MARKET_DIR))


def env(key, default=None):
    return os.environ.get(key, default)


WEB_PORT = int(env("FOLIO_PORT", "8086"))
OFFLINE = env("OFFLINE", "0") == "1"
DATA_DIR = BASE_DIR / "data"
LOG_DIR = BASE_DIR / "logs"
AMFI_NAV_URL = env("AMFI_NAV_URL", "https://www.amfiindia.com/spages/NAVAll.txt")
MFAPI_URL = env("MFAPI_URL", "https://api.mfapi.in/mf/{code}")
