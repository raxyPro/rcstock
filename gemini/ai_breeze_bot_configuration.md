[general]
# Mode: PAPER (simulates orders with live Breeze market data) | LIVE (places real Breeze orders)
mode = PAPER

# Master kill-switch (true / false). Hot-reloaded every cycle.
run = true

# ICICI Direct Breeze profile key from broker.config (e.g., ic-rax, rc-rax, rc-llp)
broker_profile = ic-rax

# Default polling interval in seconds (overridden dynamically if "interval" / "interval_sec" is set in ai_breeze_command.json)
default_interval_sec = 60

# Command JSON file watched by the bot
command_file = ai_breeze_command.json

[agent]
# Google Gemini model (requires GEMINI_API_KEY in .env or OS environment variables)
gemini_model = gemini-2.5-flash

# Default order type when placing legs: market | limit
order_type = market

# Slippage buffer % when order_type = limit
limit_buffer_pct = 0.25

[safeguards]
# Mandatory intraday auto-square-off time in IST (set blank to allow overnight positions)
eod_squareoff_time = 15:20

# Only evaluate during market hours (09:15 - 15:30 IST). Set false if testing outside market hours.
enforce_market_hours = true

[ntfy]
# Optional ntfy.sh topic for mobile push notifications (leave blank to disable)
topic = ai_breeze_bot