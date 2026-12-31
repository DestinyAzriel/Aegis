@echo off
echo ============================================================
echo   AEGIS AI FORENSIC INFRASTRUCTURE - PRODUCTION RUN
echo ============================================================
echo.
echo [STEP 1/2] Initializing Forensic Recovery Kernel (Backend)...
start "Aegis-Backend" cmd /c "python -m src.service.server"

echo [STEP 2/2] Launching Native Forensic UI (Flutter Windows)...
cd aegis_forensic_desktop
flutter run -d windows

echo.
echo ============================================================
echo   APP SHUTDOWN INITIATED
echo ============================================================
pause
