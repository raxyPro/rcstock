@echo off
rem Launcher for rcstock\libs\api_dhan.bat (keep this folder on PATH)
call "%~dp0..\libs\api_dhan.bat" %*
exit /b %ERRORLEVEL%
