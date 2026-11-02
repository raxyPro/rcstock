@echo off
rem Dealer (database mode) - runs the trades from the trader. Default paper; use: start_dealer.bat --mode live
cd /d "%~dp0"
python dbdealer.py %*
pause
