@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Start Velicham PG.ps1"
if errorlevel 1 (
  echo.
  echo Velicham PG could not start. Make sure MySQL is running and try again.
  pause
)
