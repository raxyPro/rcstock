@echo off
rem Trader - define trades, send them to the dealer, watch it work. Opens http://127.0.0.1:5100
cd /d "%~dp0"
python app.py %*
pause
