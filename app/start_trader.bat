@echo off
rem Launcher for rcstock\trade\trader\start_trader.bat (keep this folder on PATH)
call "%~dp0..\trade\trader\start_trader.bat" %*
exit /b %ERRORLEVEL%
