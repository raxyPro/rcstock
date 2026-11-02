@echo off
REM Starts the Dhan REST API (api_dhan.py).  Usage:  api_dhan.bat   or   api_dhan.bat --port 5056 --host 0.0.0.0
setlocal
cd /d "%~dp0"
if "%PYTHON%"=="" set PYTHON=python
"%PYTHON%" api_dhan.py %*
endlocal
