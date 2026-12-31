@echo off
echo ============================================================
echo   AEGIS AI FORENSIC INFRASTRUCTURE - PRODUCTION RUN
echo ============================================================
echo.

echo [STEP 1/2] Launching Compiled Forensic Engine (Backend)...
start "Aegis-Backend-Engine" /B "dist\aegis_backend\aegis_backend.exe"

echo Waiting for Forensic Engine to initialize...
timeout /t 3 /nobreak >nul

echo [STEP 2/2] Launching Native Forensic UI (Flutter Release)...
"aegis_forensic_desktop\build\windows\x64\runner\Release\aegis_forensic_desktop.exe"

echo.
echo ============================================================
echo   APP SHUTDOWN INITIATED
echo ============================================================
taskkill /IM aegis_backend.exe /F >nul 2>&1
echo Forensic Engine stopped.
pause
