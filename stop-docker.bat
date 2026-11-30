@echo off
cd /d "%~dp0"
docker compose down
echo.
echo AgriFlow is stopped. Your demo data is kept.
pause
