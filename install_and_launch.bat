@echo off
echo Installing Aegis AI Data Recovery Desktop App...
echo ==============================================

cd /d "d:\Aegis Al first data recovery system\frontend\dist-electron"

echo Installing desktop application...
"Aegis AI Data Recovery Setup 1.0.0.exe" /S

echo.
echo Installation complete!
echo.
echo Starting Aegis AI Data Recovery...
echo ================================

timeout /t 3 /nobreak >nul

echo Launching desktop app...
start "" "C:\Program Files\Aegis AI Data Recovery\Aegis AI Data Recovery.exe"

echo.
echo Desktop app launched successfully!
echo.
echo You can now use all data recovery features including:
echo - Video Recovery (MP4, AVI, MKV, MOV, WMV, FLV)
echo - Audio Recovery (MP3, WAV, FLAC, AAC, OGG, WMA)
echo - Archive Recovery (ZIP, RAR, 7Z, TAR, GZ)
echo - Plus all image and document formats
echo.
pause