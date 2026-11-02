@echo off
REM Starts the Yahoo Finance REST API (api_yahoo.py).  Usage:  api_yahoo.bat   or   api_yahoo.bat --port 5058 --host 0.0.0.0
setlocal
cd /d "%~dp0"
if "%PYTHON%"=="" set PYTHON=python
"%PYTHON%" api_yahoo.py %*
endlocal
