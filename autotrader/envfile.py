"""
autotrader\\.env - the one file for the database and broker settings of every autotrade module
(trader, dealer, terminal, run.py, breeze_test.py, breeze_check.py).

It is the FIRST source: a value filled in there wins over Windows variables (setx), SET in a Command
Prompt, and the older files (rcstock\\market\\.env, autotrader\\terminal\\.env). A line left empty is
skipped, so the older sources still apply until you fill it in.

The file is read again every time a value is needed, so the trader and the dealer pick up an edit
(for example today's BREEZE_SESSION_TOKEN) without a restart.

Lines are KEY=value (SET KEY=value also works). # or REM starts a comment. Quotes are optional.
"""
from __future__ import annotations

import os
from pathlib import Path

AUTOTRADE = Path(__file__).resolve().parent
MAIN_ENV = AUTOTRADE / ".env"


def read(path: Path = MAIN_ENV) -> dict[str, str]:
    """KEY -> value for the non-empty lines of an env file ({} if it does not exist)."""
    out: dict[str, str] = {}
    try:
        text = Path(path).read_text(encoding="utf-8-sig")
    except OSError:
        return out
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith(("#", "::")) or line[:4].upper() == "REM ":
            continue
        if line[:4].upper() == "SET ":
            line = line[4:].strip()
        key, sep, val = line.partition("=")
        key = key.strip()
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in "\"'":
            val = val[1:-1]
        elif " #" in val:                                   # KEY=value   # comment
            val = val.split(" #", 1)[0].rstrip()
        if sep and key and val:
            out[key] = val
    return out


def load(override: bool = True) -> dict[str, str]:
    """Put autotrader\\.env into this process's environment (for scripts that read os.environ).
    override=True: the file wins over what was SET before the script started."""
    vals = read()
    for k, v in vals.items():
        if override or not os.environ.get(k):
            os.environ[k] = v
    return vals


def update(values: dict[str, str], path: Path = MAIN_ENV) -> None:
    """Set KEY=value lines in the file, keeping every other line and comment as it is."""
    p = Path(path)
    lines = p.read_text(encoding="utf-8-sig").splitlines() if p.exists() else []
    done, out = set(), []
    for line in lines:
        s = line.strip()
        bare = s[4:].strip() if s[:4].upper() == "SET " else s
        key = bare.partition("=")[0].strip()
        if key in values and not s.startswith(("#", "::")):
            out.append(f"{key}={values[key]}")
            done.add(key)
        else:
            out.append(line)
    out += [f"{k}={v}" for k, v in values.items() if k not in done]
    p.write_text("\n".join(out) + "\n", encoding="utf-8")
