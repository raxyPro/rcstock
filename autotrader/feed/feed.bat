@echo off
REM Live candle engine.  feed.bat run | status | backfill | reconcile | renew | init-db | tasks   (see README.md)
REM Set PYTHON=path\to\python.exe to use a specific Python (scheduled tasks may not see your PATH).
setlocal
cd /d "%~dp0"
if "%PYTHON%"=="" set PYTHON=python
"%PYTHON%" feed.py %*
set RC=%ERRORLEVEL%
endlocal & exit /b %RC%
