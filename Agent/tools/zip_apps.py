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

# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------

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

from common.trade_cost import calculate_ic_fo_trade_cost  # moved to common/trade_cost.py
if __name__ == "__main__":
    raise SystemExit(main())
