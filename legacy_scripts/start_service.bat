@echo off
echo Aegis Recover - Service Startup
echo ==============================
echo.
echo Starting Aegis Recover service...
echo.
echo Make sure you're running this as Administrator for full capabilities.
echo.
echo Press Ctrl+C to stop the service.
echo.

python run_service.py

echo.
echo Service stopped.
pause