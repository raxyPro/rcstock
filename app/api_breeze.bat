@echo off
rem Launcher for rcstock\libs\api_breeze.bat (keep this folder on PATH)
call "%~dp0..\libs\api_breeze.bat" %*
exit /b %ERRORLEVEL%
