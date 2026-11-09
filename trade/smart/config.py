"""smart - settings and secrets.

Secrets are read (first found wins per key; real environment variables always win) from:
  1. trade\\smart\\.env        (keys for this app: GEMINI_API_KEY, OPENROUTER_API_KEY, ANTHROPIC_API_KEY)
  2. Agent\\.env               (DB_HOST, DB_PORT, DB_USER, DB_PASS, DB_NAME = stockdata)
  3. libs\\.env                (broker keys; ANTHROPIC_API_KEY may also be here)
"""
import os
from pathlib import Path

# ============================ SETTINGS (change here) ============================
SRC = "ic"                     # tblcm_min source used (ic = ICICI Breeze)
TF = 60                        # candle size in minutes (hourly)
LOAD_BARS = 400                # hourly bars read per stock for chart and analysis

SMA_LEN = 50                   # SMA length (hourly closes)
SLOPE_DAYS = 10                # SMA50 slope measured over this many trading days
RSI_LEN = 14                   # RSI length
RSI_LOOKBACK = 10              # RSI analysis over the last N hourly bars
PROMPT_BARS = 30               # hourly bars sent to the AI with each decision

CAPITAL_PER_TRADE = 100000     # rupees per new trade; qty = capital // entry price
POLL_SECONDS = 60              # live mode: how often tblcm_min is checked for new candles

# AI models (Claude API). 'manual' = the program builds the prompt, you copy it to any AI chat and paste the
# reply back (also used automatically when ANTHROPIC_API_KEY is missing or the API fails).
# 'fake' = simple built-in rules, no API call, no cost (for testing).
MODEL_LIVE = "claude-sonnet-5-5"
MODEL_SIM = "gemini-3.5-flash"    # Google free tier (was claude-haiku-5-5)
MAX_OUTPUT_TOKENS = 1200
GEMINI_GAP_SEC = 7             # free tier allows only ~5-10 calls a minute: wait this long between Gemini calls
GEMINI_RETRY_WAIT = 30         # on "too many requests" wait this long and try once more
OPENROUTER_GAP_SEC = 3.5       # OpenRouter free models: 20 calls a minute
OPENROUTER_RETRY_WAIT = 20
# USD per million tokens (input, output, cache read) - for the cost column only
PRICES = {
    "claude-sonnet-5-5": (2.00, 10.00, 0.20),
    "claude-haiku-5-5": (0.10, 0.50, 0.01),
    "claude-opus-5-5": (4.00, 20.00, 0.40),
    # Google Gemini (key GEMINI_API_KEY in trade\\smart\\.env). Free tier = no cost but few calls per minute.
    "gemini-3.5-flash": (0, 0, 0),
    "gemini-3.5-flash-lite": (0, 0, 0),
    "gemini-3.6-flash": (0, 0, 0),
    "gemini-2.5-flash": (0, 0, 0),
    # OpenRouter (key OPENROUTER_API_KEY in trade\\smart\\.env): "or:" + the model id from openrouter.ai/models.
    # ":free" models cost nothing (20 calls/min; only 50 calls/day until you have bought $10 of credits).
    # Free models come and go - "or:openrouter/free" always picks one that is available. Paid models: the
    # real cost (as charged by OpenRouter) is saved, the 0 here is only a placeholder.
    "or:openrouter/free": (0, 0, 0),
    "or:openai/gpt-oss-120b:free": (0, 0, 0),
    "or:meta-llama/llama-3.3-70b-instruct:free": (0, 0, 0),
    "manual": (0, 0, 0),
    "fake": (0, 0, 0),
}
# ================================================================================

APP_DIR = Path(__file__).resolve().parent
RCSTOCK_DIR = APP_DIR.parent.parent
ENV_FILES = [APP_DIR / ".env", RCSTOCK_DIR / "Agent" / ".env", RCSTOCK_DIR / "libs" / ".env"]


def _load_env():
    for path in ENV_FILES:
        try:
            for line in path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    if v.strip():                      # empty value = not set (a later file may have it)
                        os.environ.setdefault(k.strip(), v.strip())
        except OSError:
            pass


_load_env()


def env(key, default=None):
    return os.environ.get(key) or default


def key_for(model):
    """API key needed for a model, or None when the key is missing ('fake' / 'manual' need none)."""
    if model in ("fake", "manual"):
        return "-"
    return env(key_name(model))


def key_name(model):
    if model.startswith("gemini"):
        return "GEMINI_API_KEY"
    if model.startswith("or:"):
        return "OPENROUTER_API_KEY"
    return "ANTHROPIC_API_KEY"


DB = {
    "host": env("SMART_DB_HOST", env("DB_HOST", "127.0.0.1")),
    "port": int(env("SMART_DB_PORT", env("DB_PORT", "3306"))),
    "user": env("SMART_DB_USER", env("DB_USER", "rax")),
    "password": env("SMART_DB_PASS", env("DB_PASS", "")),
    "database": env("SMART_DB_NAME", "stockdata"),
}
