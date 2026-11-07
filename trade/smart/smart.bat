@echo off
rem smart - hourly analysis + AI trade decisions.  smart.bat [port]
cd /d %~dp0
python app.py %*
