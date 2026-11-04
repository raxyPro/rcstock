@echo off
rem Launcher for rcstock\web\trade.bat (keep this folder on PATH)
call "%~dp0..\web\trade.bat" %*
exit /b %ERRORLEVEL%
