@echo off
rem Event bot - rules from the terminal's Events tab (symbol -> condition -> trade). Paper by default.
rem   start_eventbot.bat                     paper (real prices, no orders)
rem   start_eventbot.bat --mode live --yes   REAL orders
cd /d "%~dp0"
python bot.py %*
pause
