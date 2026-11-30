@echo off
setlocal
cd /d "%~dp0"
title AgriFlow

where docker >nul 2>&1
if errorlevel 1 goto nodocker

docker info >nul 2>&1
if not errorlevel 1 goto ready

echo Starting Docker Desktop. This can take a few minutes...
if exist "%ProgramFiles%\Docker\Docker\Docker Desktop.exe" start "" "%ProgramFiles%\Docker\Docker\Docker Desktop.exe"
set /a tries=0

:wait
timeout /t 5 /nobreak >nul
docker info >nul 2>&1
if not errorlevel 1 goto ready
set /a tries+=1
if %tries% lss 48 goto wait
echo.
echo Docker Desktop is not ready yet. Open it, wait until it says it is running,
echo then double-click this file again.
goto end

:ready
echo.
echo Building and starting AgriFlow. The first run downloads files and takes several minutes.
docker compose up -d --build --wait
if errorlevel 1 goto failed

echo.
echo AgriFlow is running.
echo   Farmer App:   http://localhost:8081
echo   Manager App:  http://localhost:8082
echo   API check:    http://localhost:8080/api/health
echo.
echo To stop it, double-click stop-docker.bat
start "" http://localhost:8081
start "" http://localhost:8082
goto end

:nodocker
echo Docker Desktop is not installed.
echo Install it with:  winget install --id Docker.DockerDesktop -e
echo Then restart the computer, open Docker Desktop once, and run this file again.
goto end

:failed
echo.
echo Something went wrong. Copy the error lines above.
echo More detail:  docker compose logs

:end
echo.
pause
