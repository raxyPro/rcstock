@echo off
rem Option chain + backtest: starts PHP's built-in server on http://localhost:8090 and opens the page.
cd /d "%~dp0"
set PHP=php
where php >nul 2>nul || set PHP=C:\xampp\php\php.exe
if not exist "%PHP%" if not "%PHP%"=="php" (echo PHP not found - install PHP 8 or XAMPP, or add its folder to PATH & pause & exit /b 1)
start "" http://localhost:8090/oc.php
echo Option chain backtest on http://localhost:8090/oc.php   (Ctrl+C to stop)
"%PHP%" -S localhost:8090 -t "%~dp0"
