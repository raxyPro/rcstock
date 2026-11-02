"""Moved to rcstock\\libs\\nse_fetch_missing.py - this stub runs it, so the old command still works.

    python nse_fetch_missing.py [START END]      (from the Agent folder)
"""
import runpy
import sys
from pathlib import Path

LIB = Path(__file__).resolve().parent.parent / "libs" / "nse_fetch_missing.py"
sys.argv[0] = str(LIB)
runpy.run_path(str(LIB), run_name="__main__")
