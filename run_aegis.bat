@echo off
title Aegis Recover Launcher
cd /d "%~dp0"
echo Starting Aegis Recover Backend (Test Mode)...
set AEGIS_TEST_MODE=1
start "Aegis Backend" /b .venv\Scripts\python.exe -m src.service.server
timeout /t 2 /nobreak >nul
echo Starting Aegis Desktop GUI on screen...
powershell -ExecutionPolicy Bypass -File "%~dp0scripts\launch_desktop_ui.ps1"
