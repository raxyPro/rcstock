@echo off
rem Launcher for rcstock\libs\login.bat (keep this folder on PATH)
call "%~dp0..\libs\login.bat" %*
exit /b %ERRORLEVEL%
