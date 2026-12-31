@echo off
echo ============================================
echo   Aegis AI Data Recovery - Desktop Setup
echo ============================================
echo.

echo [1/4] Installing Electron dependencies...
cd frontend
call npm install --save-dev electron@^27.0.0 electron-builder@^24.6.0 concurrently@^8.2.0 wait-on@^7.0.1

echo.
echo [2/4] Merging Electron configuration...
echo Please manually merge package-electron.json into package.json
echo (Copy the "main", "build", and "scripts" sections)
pause

echo.
echo [3/4] Creating app icons...
echo Place your icon.png (512x512) in frontend/public/
echo Then run: npm install -g electron-icon-maker
echo           electron-icon-maker --input=public/icon.png --output=./public
pause

echo.
echo [4/4] Setup complete!
echo.
echo To run in development:  npm run dev
echo To build for Windows:   npm run build:win
echo.
echo Output will be in: frontend/dist-electron/
echo.
pause
