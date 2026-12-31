<#
.SYNOPSIS
    Runs AegisRecover in Demo Mode with synthetic media specimens.
.DESCRIPTION
    1. Generates a synthetic dataset of known files (photos, damaged JPEG, PDF, MP4, unnamed carve).
    2. Ensures the Aegis privileged backend is running in AEGIS_TEST_MODE.
    3. Launches the AegisRecover desktop application onto the user session.
#>

$ErrorActionPreference = "Stop"

$Workspace = "D:\Aegis Al first data recovery system"
$PythonExe = Join-Path $Workspace ".venv\Scripts\python.exe"
$DemoScript = Join-Path $Workspace "scripts\create_demo_image.py"
$DesktopExe = Join-Path $Workspace "aegis_forensic_desktop\build\windows\x64\runner\Debug\aegis_forensic_desktop.exe"

Write-Host "==================================================" -ForegroundColor Cyan
Write-Host "   AegisRecover Desktop - Automated Demo Mode     " -ForegroundColor Cyan
Write-Host "==================================================" -ForegroundColor Cyan

# 1. Generate Synthetic Media
Write-Host "[1/3] Generating synthetic demo media..." -ForegroundColor Yellow
& $PythonExe $DemoScript
if ($LASTEXITCODE -ne 0) {
    Write-Error "Failed to generate demo media."
    exit $LASTEXITCODE
}

# 2. Check / Start Backend Service
Write-Host "[2/3] Checking Aegis backend service..." -ForegroundColor Yellow
$BackendHealthy = $false
try {
    $res = Invoke-RestMethod -Uri "http://127.0.0.1:8002/api/health" -Method Get -TimeoutSec 2 -ErrorAction Stop
    if ($res.status -eq "ok" -or $res.status -eq "healthy") {
        $BackendHealthy = $true
        Write-Host "       Aegis backend is currently running and healthy on port 8002." -ForegroundColor Green
    }
} catch {
    $BackendHealthy = $false
}

if (-not $BackendHealthy) {
    Write-Host "       Starting backend service with AEGIS_TEST_MODE=1..." -ForegroundColor Yellow
    $env:AEGIS_TEST_MODE = "1"
    Start-Process -FilePath $PythonExe -ArgumentList "-m src.service.server" -WorkingDirectory $Workspace -WindowStyle Hidden
    Start-Sleep -Seconds 2
    Write-Host "       Backend service started." -ForegroundColor Green
}

# 3. Launch Desktop UI
Write-Host "[3/3] Launching Aegis desktop UI on user desktop..." -ForegroundColor Yellow
if (-not (Test-Path $DesktopExe)) {
    Write-Error "Desktop executable not found at $DesktopExe. Please build first with 'flutter build windows'."
    exit 1
}

# Use launch_desktop_ui.ps1 if available to attach to WinSta0\Default
$LaunchScript = Join-Path $Workspace "scripts\launch_desktop_ui.ps1"
if (Test-Path $LaunchScript) {
    & powershell.exe -ExecutionPolicy Bypass -File $LaunchScript
} else {
    Start-Process -FilePath $DesktopExe -WorkingDirectory (Split-Path $DesktopExe)
}

Write-Host "==================================================" -ForegroundColor Green
Write-Host " Demo launched successfully!                      " -ForegroundColor Green
Write-Host " Demo media path: D:\tmp\aegis_demo_media         " -ForegroundColor Green
Write-Host "==================================================" -ForegroundColor Green
