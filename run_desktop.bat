@echo off
echo ============================================================
echo   AEGIS AI DATA RECOVERY - INTEGRATED COMMAND CENTER
echo ============================================================
echo.
echo [STEP 1/3] Initializing Forensic Recovery Kernel (Backend)...
start "Aegis-Backend" cmd /c "python -m uvicorn src.service.server:app --host 127.0.0.1 --port 8002"

echo [STEP 2/3] Launching Cognitive UI Node (Frontend)...
cd frontend
start "Aegis-Frontend" cmd /c "npm run dev"

echo [STEP 3/3] Synchronizing Desktop Environment (Electron)...
echo Waiting for UI node to stabilize on port 5174...
call npm run dev:electron

echo.
echo ============================================================
echo   APP SHUTDOWN INITIATED
echo ============================================================
pause
