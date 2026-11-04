@echo off
rem Launcher for rcstock\trade\dealer\start_dealer.bat (keep this folder on PATH)
call "%~dp0..\trade\dealer\start_dealer.bat" %*
exit /b %ERRORLEVEL%
