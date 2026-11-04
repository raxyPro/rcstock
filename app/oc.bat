@echo off
rem Launcher for rcstock\web\oc.bat (keep this folder on PATH)
call "%~dp0..\web\oc.bat" %*
exit /b %ERRORLEVEL%
