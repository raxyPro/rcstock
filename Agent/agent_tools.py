"""
Create zip files for each app found under a root directory.

An "app" is a folder that contains:
- app.py
- static/app.js
- templates/index.html

Zips are named app1.zip, app2.zip, ... in the output directory.

Usage:
  python agent_tool.py
  python agent_tool.py --root "C:\\path\\to\\project" --outdir "C:\\path\\to\\zips"
"""

from __future__ import annotations

import argparse
import zipfile
from pathlib import Path

REQUIRED_FILES = [
    Path("app.py"),
    Path("static") / "app.js",
    Path("templates") / "index.html",
]


def find_app_roots(root: Path) -> list[Path]:
    roots: list[Path] = []

    # Check root itself
    if all((root / f).exists() for f in REQUIRED_FILES):
        roots.append(root)

    # Check subdirectories (1 level deep) to avoid heavy scans
    for child in root.iterdir():
        if not child.is_dir():
            continue
        if all((child / f).exists() for f in REQUIRED_FILES):
            roots.append(child)

    return roots


def build_zip(app_root: Path, zip_path: Path) -> None:
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel in REQUIRED_FILES:
            fp = app_root / rel
            if fp.exists():
                zf.write(fp, arcname=str(rel).replace("\\", "/"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--root",
        default=".",
        help="Root folder to scan for apps (default: current directory)",
    )
    ap.add_argument(
        "--outdir",
        default=".",
        help="Output directory for zip files (default: current directory)",
    )
    args = ap.parse_args()

    root = Path(args.root).resolve()
    outdir = Path(args.outdir).resolve()

    app_roots = find_app_roots(root)
    if not app_roots:
        print("No apps found. Expected app.py, static/app.js, templates/index.html.")
        return 1

    for idx, app_root in enumerate(app_roots, start=1):
        zip_name = f"app{idx}.zip"
        zip_path = outdir / zip_name
        build_zip(app_root, zip_path)
        print(f"Created {zip_path} from {app_root}")

    return 0

def calculate_ic_fo_trade_cost(row):
    cont = str(row['cont'])
    act = str(row['act']).strip().lower()
    qty = float(row['qty'])
    entp = float(row['entp'])

    cont_l = cont.lower()

    # value / premium turnover
    value = qty * entp

    # exchange detection
    is_bse = "bsesen" in cont_l and "nse" not in cont_l
    is_nse = not is_bse

    # lot size
    if "nifty" in cont_l:
        lot1 = 65
    elif "cnxban" in cont_l:
        lot1 = 30
    elif "hdfban" in cont_l:
        lot1 = 550
    elif "bsesen" in cont_l:
        lot1 = 20
    elif "orafin" in cont_l:
        lot1 = 75
    elif "dixtec" in cont_l:
        lot1 = 50
    elif "raivik" in cont_l:
        lot1 = 1525

    lots = qty / lot1

    # N: brokerage
    brokerage = lots * 9.0

    # J: STT
    stt = 0.0
    if act == "sell":
        if is_nse:
            # options sell premium STT from 1-Apr-2026
            stt = value * 0.0015      # 0.15%
        else:
            # keep same unless you have a broker-specific BSE rule
            stt = value * 0.0015

    # K: transaction charges
    if is_nse:
        # NSE equity options = Rs 3553 per crore premium from 1-Mar-2026
        txn = value * (3553 / 10000000.0)   # 0.0003553
    else:
        # keep your earlier BSE assumption unless you have exact broker note
        txn = value * 0.000325

    # L: stamp duty (buy only)
    stamp = 0.0
    if act == "buy":
        stamp = value * 0.00003      # 0.003%

    # M: SEBI turnover charges
    sebi = value * 0.000001          # Rs 10 per crore

    # O: GST
    # Your contract note matches GST on brokerage + txn + sebi
    gst = 0.18 * (brokerage + txn + sebi)

    # P: total
    total = stt + txn + stamp + sebi + brokerage + gst

    retd= {
        "stt": round(stt, 2),
        "txn": round(txn, 2),
        "stamp": round(stamp, 2),
        "sebi": round(sebi, 2),
        "brokerage": round(brokerage, 2),
        "gst": round(gst, 2),
        "total": round(total, 2),
    }
    #if "bsesen" in cont_l:
        #print( qty , entp,value,is_bse,is_nse,cont,retd)
    return total
if __name__ == "__main__":
    raise SystemExit(main())
