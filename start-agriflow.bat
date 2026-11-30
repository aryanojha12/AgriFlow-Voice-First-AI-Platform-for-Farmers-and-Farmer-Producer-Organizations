
@echo off
title AgriFlow - All Applications

echo =====================================
echo       AGRIFLOW STARTING...
echo =====================================

:: Start Backend
start "AgriFlow Backend" cmd /k "cd /d C:\Users\ABC\agriflow\backend && if not exist .venv\Scripts\python.exe python -m venv .venv && .venv\Scripts\python.exe -m pip install -r requirements.txt && .venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000"

:: Start Farmer App
start "AgriFlow Farmer App" cmd /k "cd /d C:\Users\ABC\agriflow\farmer-app && if not exist node_modules npm install && npm run dev"

:: Start Manager App
start "AgriFlow Manager App" cmd /k "cd /d C:\Users\ABC\agriflow\manager-app && if not exist node_modules npm install && npm run dev"

echo.
echo All three startup windows have been opened.
echo Wait for the servers to finish starting.
echo.
pause
