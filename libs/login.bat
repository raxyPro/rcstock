@echo off
REM Daily broker login.  Usage:  login.bat ic-rax or login.bat ic-rax 55728147 or login.bat all or login.bat list
REM Health check:  login.bat ic-rax test   or   login.bat all test   (checks today's session with live read-only API calls)
REM Profiles live in broker.config; set PYTHON=path\to\python.exe to use a specific Python.
setlocal
cd /d "%~dp0"
if "%PYTHON%"=="" set PYTHON=python
"%PYTHON%" login.py %*
set RC=%ERRORLEVEL%
endlocal & exit /b %RC%
