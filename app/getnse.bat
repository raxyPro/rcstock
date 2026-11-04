@echo off
rem Launcher for rcstock\Agent\getnse.bat (keep this folder on PATH)
pushd "%~dp0..\Agent"
call getnse.bat %*
set RC=%ERRORLEVEL%
popd
exit /b %RC%
