@echo off
REM Starts the Breeze REST API (api_breeze.py).  Usage:  api_breeze.bat   or   api_breeze.bat --port 5055 --host 0.0.0.0
setlocal
cd /d "%~dp0"
if "%PYTHON%"=="" set PYTHON=python
"%PYTHON%" api_breeze.py %*
endlocal
