@echo off
REM Starts the Zerodha REST API (api_zerodha.py).  Usage:  api_zerodha.bat   or   api_zerodha.bat --port 5057 --host 0.0.0.0
setlocal
cd /d "%~dp0"
if "%PYTHON%"=="" set PYTHON=python
"%PYTHON%" api_zerodha.py %*
endlocal
