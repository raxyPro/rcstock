"""
All tunable settings for the auto-trade agent.
Credentials are NOT stored here — they come from environment variables
(see README.md): BREEZE_API_KEY, BREEZE_API_SECRET, BREEZE_SESSION_TOKEN.
"""

VERSION = "2026-10-18d"

# ---------------------------------------------------------------- mode
# "sim"   : offline simulator (fake market + fast clock) — for testing logic
# "paper" : real Breeze quotes, simulated fills, NO orders sent
# "live"  : real orders on your ICICI account
MODE = "paper"

# ---------------------------------------------------------------- instrument
UNDERLYING = "NIFTY"          # Breeze stock_code for Nifty 50
STRIKE_STEP = 50
LOT_SIZE = 65                 # VERIFY current NSE Nifty lot size before going live
LOTS = 1

# Weekly expiry weekday (Mon=0 ... Sun=6). Nifty weekly expiry is Tuesday.
EXPIRY_WEEKDAY = 1
EXPIRY_OVERRIDE = None        # e.g. "2026-10-20" to force a specific expiry
USE_NEXT_EXPIRY_ON_EXPIRY_DAY = False   # True = don't sell 0DTE on expiry day

# ---------------------------------------------------------------- strategy: short straddle
ENTRY_TIME = "09:20"          # IST
EXIT_TIME = "14:00"           # IST — hard time exit
LATE_ENTRY_MINUTES = 30       # if started later than ENTRY_TIME + this, skip the day

# Stop-loss: "combined" = exit both legs when total MTM loss >= SL_PCT% of credit
#            "per_leg"  = exit a leg when its premium rises SL_PCT% above its entry
SL_MODE = "combined"
SL_PCT = 50

# Optional protective wings (buy OTM CE/PE before selling). Off = naked straddle.
HEDGE_WINGS = False
HEDGE_DISTANCE = 800          # points from ATM for the bought wings

# ---------------------------------------------------------------- risk controls
MAX_LOSS_RS = 15000           # hard rupee cap on MTM loss; exits everything
STALE_QUOTE_EXIT_SECONDS = 120  # exit all if quotes fail this long while in a position
MAX_EXIT_RETRIES = 5

# ---------------------------------------------------------------- execution
POLL_SECONDS = 10             # 2 legs every 10s = 12 calls/min, ~3,300/day: fits ICICI's 5,000/day
API_CALLS_PER_MINUTE = 80     # ICICI limit is 100/min - keep headroom for orders
API_CALLS_PER_DAY = 4800      # ICICI limit is 5,000/day
ORDER_FILL_TIMEOUT = 30       # seconds to wait for a fill before cancelling
PAPER_SLIPPAGE_PCT = 0.5      # paper/sim fills are this % worse than LTP

# ---------------------------------------------------------------- backtest (run_backtest.py)
BACKTEST_POLL_SECONDS = 60    # backtest checks exits once per 1-minute candle
# Estimated charges per fill - check against your ICICI contract note
BACKTEST_CHARGES = {
    "brokerage_per_order": 20.0, "stt_sell_pct": 0.1, "exchange_pct": 0.0355,
    "sebi_pct": 0.0001, "stamp_buy_pct": 0.003, "gst_pct": 18.0,
}
# Nifty weekly expiry weekday over time (Mon=0): Thursday, then Tuesday from 1 Sep 2025
EXPIRY_SCHEDULE = [("2000-01-01", 3), ("2025-09-01", 1)]

# ---------------------------------------------------------------- files
# Keep state OUTSIDE Dropbox/OneDrive: sync clients lock files mid-trade.
import os as _os
STATE_DIR = _os.path.join(_os.environ.get("LOCALAPPDATA") or _os.path.expanduser("~"), "autotrade", "state")
LOG_DIR = "logs"
KILL_FILE = "STOP"            # create this file to flatten and stop the agent
