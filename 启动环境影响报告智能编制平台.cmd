@echo off
cd /d "%~dp0"
docker compose config --quiet || goto error
docker compose up -d --build --wait || goto error
start "" "http://127.0.0.1:18765/#projects"
exit /b
:error
echo Check Docker Desktop and port 18765.
pause
exit /b 1
