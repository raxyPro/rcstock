import os
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent

print(f"Script location : {Path(__file__).resolve()}")
print(f"Working dir     : {Path.cwd()}\n")

found_env = None
loaded_keys = []

for parent in [SCRIPT_DIR, *SCRIPT_DIR.parents]:
    env_file = parent / ".env"
    exists = env_file.exists()
    print(f"Checking: {env_file} -> {'FOUND' if exists else 'not found'}")

    if exists:
        found_env = env_file
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                key = k.strip()
                val = v.strip().strip('"').strip("'")
                os.environ.setdefault(key, val)
                loaded_keys.append(key)
        break

print("\n" + "-" * 60)
if found_env:
    print(f"Active .env file: {found_env}")
    print(f"Keys in file    : {loaded_keys}")
    print(f"NSE_FILES_DIR   : {os.getenv('NSE_FILES_DIR', '<NOT SET>')}")
    print(f"DOWNLOAD_DIR    : {os.getenv('DOWNLOAD_DIR', '<NOT SET>')}")
    print(f"BASE_DIR        : {os.getenv('BASE_DIR', '<NOT SET>')}")
    print(f"DATA_DIR        : {os.getenv('DATA_DIR', '<NOT SET>')}")
else:
    print("No .env file found in SCRIPT_DIR or any parent directory.")