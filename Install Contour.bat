@echo off
title Install Contour
cd /d "%~dp0"
if not exist "app\install.py" (
  echo Please extract the whole zip first: right-click it and choose Extract All.
  pause
  exit /b 1
)
where py >nul 2>nul
if errorlevel 1 (python "app\install.py") else (py -3 "app\install.py")
echo.
pause
