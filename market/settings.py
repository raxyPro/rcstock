"""Settings for the market data system, read from market/.env (see .env.example)."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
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


def env(key, default=None):
    return os.environ.get(key, default)


# --- database ---
DB = {
    "host": env("DB_HOST", "localhost"),
    "port": int(env("DB_PORT", "3306")),
    "user": env("DB_USER", "raxst"),
    "password": env("DB_PASS", ""),
    "database": env("DB_NAME", "rcstock"),
}
# 1 = pure-Python MySQL driver (default: the C extension crashes Python with some servers, e.g. XAMPP MariaDB
# on Windows Server). 0 = use the faster C extension if it works on this PC (check with tools\dbcheck.py).
DB_USE_PURE = env("DB_USE_PURE", "1") != "0"

# --- data provider ---
PROVIDER = env("PROVIDER", "zerodha")          # zerodha | fake
# Zerodha goes through the shared broker library rcstock/libs (srvZerodha.py): keys in libs/.env,
# profile in libs/broker.config, daily session in libs/broker_session.json (log in with libs\\login.bat zerodha-rax).
LIBS_DIR = Path(env("RCSTOCK_LIBS", str(BASE_DIR.parent / "libs"))).resolve()
ZERODHA_PROFILE = env("ZERODHA_PROFILE", "zerodha-rax")

# --- history / update rules ---
HISTORY_YEARS = int(env("HISTORY_YEARS", "8"))
DELTA_LOOKBACK_DAYS = int(env("DELTA_LOOKBACK_DAYS", "15"))   # re-fetch window used to detect adjustments
CA_TOLERANCE = float(env("CA_TOLERANCE", "0.005"))            # 0.5% close mismatch => history was adjusted

# --- universe files ---
INDICES_FILE = BASE_DIR / "universe" / "indices.csv"
INDEX_CSV_DIR = BASE_DIR / "data" / "index_csv"               # downloaded + manually placed constituent CSVs
NIFTYINDICES_BASE = "https://www.niftyindices.com/IndexConstituent/"
OFFLINE = env("OFFLINE", "0") == "1"                           # 1 = never download, use files in INDEX_CSV_DIR
UNIVERSE_REFRESH_DAYS = int(env("UNIVERSE_REFRESH_DAYS", "7"))  # re-download index member lists after this many days

# --- master list of every listed stock (search + IPO watchlists) ---
MASTER_DIR = BASE_DIR / "data" / "master"                       # downloaded + manually placed exchange lists
MASTER_REFRESH_DAYS = int(env("MASTER_REFRESH_DAYS", "1"))      # 1 = download once a day

LOG_DIR = BASE_DIR / "logs"
for _d in (INDEX_CSV_DIR, MASTER_DIR, LOG_DIR):
    _d.mkdir(parents=True, exist_ok=True)
