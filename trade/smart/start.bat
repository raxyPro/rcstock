@echo off
rem smart - start the app and open it in the browser.  start.bat [port]
cd /d %~dp0
set PORT=%1
if "%PORT%"=="" set PORT=5070
rem stop an old smart still running on this port (else the old pages keep showing)
for /f "tokens=5" %%p in ('netstat -ano ^| findstr /r /c:":%PORT% .*LISTENING"') do taskkill /f /pid %%p >nul 2>&1
title smart - keep this window open (close = stop)
python app.py %PORT% --open
pause
