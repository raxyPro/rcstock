@echo off
rem Launcher for rcstock\market\market.bat (keep this folder on PATH)
call "%~dp0..\market\market.bat" %*
exit /b %ERRORLEVEL%
