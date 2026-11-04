@echo off
rem Launcher for rcstock\Agent\runag.bat (keep this folder on PATH)
call "%~dp0..\Agent\runag.bat" %*
exit /b %ERRORLEVEL%
