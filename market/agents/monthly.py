"""Kept for compatibility - bar building lives in agents/bars.py (daily, weekly, monthly)."""
from agents.bars import build as _build


def build():
    return _build(timeframes=("M",))
