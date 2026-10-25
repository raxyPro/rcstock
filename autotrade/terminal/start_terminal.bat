@echo off
rem Breeze terminal - double-click to start (add --demo after app.py for the pretend market)
cd /d "%~dp0"
python app.py %*
pause
