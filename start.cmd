@echo off
cd /d "%~dp0"
docker compose build worker
if errorlevel 1 (
  pause
  exit /b 1
)
docker compose up -d --no-build --scale worker=2
if errorlevel 1 (
  echo Start Docker Desktop and check the errors above.
  pause
  exit /b 1
)
powershell.exe -NoProfile -Command "foreach ($attempt in 1..45) { try { if ((Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:8501/_stcore/health' -TimeoutSec 2).StatusCode -eq 200) { exit 0 } } catch {} Start-Sleep -Seconds 2 }; exit 1"
if errorlevel 1 (
  docker compose logs --tail 20 web worker
  pause
  exit /b 1
)
start "" http://127.0.0.1:8501