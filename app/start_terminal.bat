@echo off
rem Launcher for rcstock\trade\terminal\start_terminal.bat (keep this folder on PATH)
call "%~dp0..\trade\terminal\start_terminal.bat" %*
exit /b %ERRORLEVEL%
