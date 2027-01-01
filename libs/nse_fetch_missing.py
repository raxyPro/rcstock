"""
Download missing NSE CM and FO UDiFF bhavcopies from nsearchives.
Saves into the same folder eod_nse.py already searches.

Lives in rcstock\\libs (moved from rcstock\\Agent on 2-Nov-2026; Agent\\nse_fetch_missing.py still runs it).

Usage:
    python libs\\nse_fetch_missing.py                  # default: last 10 days to today
    python libs\\nse_fetch_missing.py 2026-09-25 2026-10-14

Weekdays are fetched, plus any weekend / holiday of the last 10 days on which NIFTY actually traded
per Yahoo (special sessions such as Diwali Muhurat trading) - see srv_tradedays.py.
"""
import os, sys, time, datetime as dt

from pathlib import Path
import requests

LIBS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(LIBS_DIR))
from srv_tradedays import extra_trading_days


def _load_env() -> None:
    for folder in [LIBS_DIR, *LIBS_DIR.parents]:
        env_file = folder / ".env"
        if env_file.exists():
            for line in env_file.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
            break
_load_env()

_default_dest = (
    str(Path(os.environ["DATA_DIR"]) / "nseFiles")
    if os.environ.get("DATA_DIR")
    else r"C:\Users\Hp\ramsc-od\OneDrive\Data\nseFiles"
)

DEST = Path(os.environ.get("NSE_DEST", _default_dest)).expanduser()
END = dt.date.today().isoformat()
LOOKBACK_DAYS = int(os.environ.get("NSE_LOOKBACK_DAYS", "10"))
START = (dt.date.today() - dt.timedelta(days=LOOKBACK_DAYS)).isoformat()
SEGMENTS = {"CM": "cm", "FO": "fo"}
REQUEST_DELAY_SEC = float(os.environ.get("NSE_REQUEST_DELAY_SEC", "0.7"))
REQUEST_TIMEOUT_SEC = int(os.environ.get("NSE_REQUEST_TIMEOUT_SEC", "30"))

HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/128.0 Safari/537.36"),
    "Accept": "*/*",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.nseindia.com/all-reports",
}


def weekdays(start, end):
    d = dt.date.fromisoformat(start)
    e = dt.date.fromisoformat(end)
    while d <= e:
        if d.weekday() < 5:
            yield d
        d += dt.timedelta(days=1)


def main():
    start, end = (sys.argv[1], sys.argv[2]) if len(sys.argv) == 3 else (START, END)
    print(f"NSE fetch {start} -> {end}, saving to {DEST}", flush=True)
    DEST.mkdir(parents=True, exist_ok=True)

    s = requests.Session()
    s.headers.update(HEADERS)
    try:  # prime cookies; archives usually work without, but this helps
        s.get("https://www.nseindia.com", timeout=15)
    except requests.RequestException:
        pass

    days = list(weekdays(start, end))
    d0, d1 = dt.date.fromisoformat(start), dt.date.fromisoformat(end)
    # weekdays are always tried; add weekend sessions (Muhurat Sunday ...) Yahoo shows NIFTY traded on
    cal = list(weekdays(min(start, (dt.date.today() - dt.timedelta(days=15)).isoformat()), END))
    extra = [d for d in extra_trading_days(cal) if d0 <= d <= d1]
    days = sorted(set(days) | set(extra))

    got, skipped, failed = [], [], []
    for d in days:
        ymd = d.strftime("%Y%m%d")
        for seg, path in SEGMENTS.items():
            name = f"BhavCopy_NSE_{seg}_0_0_0_{ymd}_F_0000.csv.zip"
            target = DEST / d.strftime("%Y") / name   # year folder, as eod_nse.py expects
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists() and target.stat().st_size > 0:
                skipped.append(name)
                continue
            url = f"https://nsearchives.nseindia.com/content/{path}/{name}"
            print(f"  fetching {name} ...", end=" ", flush=True)
            try:
                r = s.get(url, timeout=REQUEST_TIMEOUT_SEC)
            except requests.RequestException as e:
                failed.append((name, str(e)))
                continue
            print(r.status_code, len(r.content), "bytes", flush=True)
            if r.status_code == 200 and r.content[:2] == b"PK":
                target.write_bytes(r.content)
                got.append(name)
            elif r.status_code == 404:
                failed.append((name, "404 (holiday or not yet published)"))
            else:
                failed.append((name, f"HTTP {r.status_code}"))
            time.sleep(REQUEST_DELAY_SEC)  # be polite to NSE

    print(f"Downloaded {len(got)}, already present {len(skipped)}, failed {len(failed)}")
    for n in got:
        print("  +", n)
    for n, why in failed:
        print("  x", n, "-", why)


if __name__ == "__main__":
    main()
