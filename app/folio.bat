@echo off
rem Launcher for rcstock\folio\folio.bat (keep this folder on PATH)
call "%~dp0..\folio\folio.bat" %*
exit /b %ERRORLEVEL%
