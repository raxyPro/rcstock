@echo off
rem Launcher for rcstock\libs\api_zerodha.bat (keep this folder on PATH)
call "%~dp0..\libs\api_zerodha.bat" %*
exit /b %ERRORLEVEL%
