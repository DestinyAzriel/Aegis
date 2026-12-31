@echo off
cd /d "%~dp0frontend"
start "Aegis-Backend" cmd /c "python -m uvicorn src.service.server:app --host 127.0.0.1 --port 8002"
start "Aegis-Frontend" npm run dev
