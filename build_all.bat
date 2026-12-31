@echo off
set PYTHONPATH=%~dp0
echo ============================================================
echo AEGIS AI FORENSIC NODE - FULL PRODUCTION BUILD
echo ============================================================

echo [1/4] Building Python backend with PyInstaller...
cd src
pip install pyinstaller pywin32 wmi psutil fastapi uvicorn jinja2 weasyprint reportlab httpx pytest pytest-asyncio aiofiles
pyinstaller -y --onedir --name aegis_backend ^
  --distpath ..\dist ^
  --hidden-import=wmi ^
  --hidden-import=win32api ^
  --hidden-import=win32file ^
  --hidden-import=pywintypes ^
  --hidden-import=uvicorn.logging ^
  --hidden-import=uvicorn.loops ^
  --hidden-import=uvicorn.loops.auto ^
  --hidden-import=uvicorn.protocols ^
  --hidden-import=uvicorn.protocols.http ^
  --hidden-import=uvicorn.protocols.http.auto ^
  service/server.py
cd ..

echo [2/4] Building Flutter desktop app...
cd aegis_forensic_desktop
call flutter build windows --release
cd ..

echo [3/4] Running Forensic Pipeline Tests...
cd src
pytest ..\tests\test_full_pipeline.py -v --tb=short
cd ..

echo [4/4] Generating Windows Installer...
"C:\Program Files (x86)\Inno Setup 6\ISCC.exe" installer\aegis_setup.iss

echo ============================================================
echo BUILD COMPLETE. Installer located at: installer\Output
echo ============================================================
