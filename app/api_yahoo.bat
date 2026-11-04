@echo off
rem Launcher for rcstock\libs\api_yahoo.bat (keep this folder on PATH)
call "%~dp0..\libs\api_yahoo.bat" %*
exit /b %ERRORLEVEL%
