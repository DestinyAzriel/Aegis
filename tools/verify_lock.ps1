<#
.SYNOPSIS
    CI verification script for hash-locked dependencies.
.DESCRIPTION
    Rebuilds a clean test virtual environment from requirements.runtime.lock
    using pip's strict --require-hashes flag. Fails on any hash mismatch,
    tampered wheel, version drift, or broken dependency graph.
#>

param(
    [string]$VenvPath = "d:\Aegis Al first data recovery system\.tmp\verify_venv",
    [string]$LockFile = "d:\Aegis Al first data recovery system\requirements.runtime.lock"
)

$ErrorActionPreference = "Stop"

Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "   AEGISRECOVER HASH-LOCK CI VERIFICATION SUITE" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan

$ProjectRoot = "d:\Aegis Al first data recovery system"
Set-Location $ProjectRoot

# Set safe temp paths
if (-not (Test-Path "D:\tmp")) {
    New-Item -ItemType Directory -Path "D:\tmp" -Force | Out-Null
}
$env:TEMP = "D:\tmp"
$env:TMP = "D:\tmp"

# Step 1: Check Lockfile existence
if (-not (Test-Path $LockFile)) {
    Write-Error "Lock file not found: $LockFile"
    exit 1
}
Write-Host "[1/5] Lockfile found: $LockFile" -ForegroundColor Green

# Step 2: Clean and recreate virtual environment
Write-Host "[2/5] Creating clean virtual environment at $VenvPath..." -ForegroundColor Yellow
if (Test-Path $VenvPath) {
    Remove-Item -Path $VenvPath -Recurse -Force
}
$BasePython = ".venv\Scripts\python.exe"
if (-not (Test-Path $BasePython)) {
    $BasePython = "python.exe"
}
& $BasePython -m venv $VenvPath
if ($LASTEXITCODE -ne 0) {
    Write-Error "Failed to create virtual environment"
    exit 1
}

$VenvPip = Join-Path $VenvPath "Scripts\pip.exe"
$VenvPy = Join-Path $VenvPath "Scripts\python.exe"

# Step 3: Upgrade pip to latest
Write-Host "[3/5] Upgrading pip in clean venv..." -ForegroundColor Yellow
& $VenvPy -m pip install --upgrade pip --quiet
if ($LASTEXITCODE -ne 0) {
    Write-Error "Failed to upgrade pip"
    exit 1
}

# Step 4: Strict Hash-Locked Install
Write-Host "[4/5] Running pip install --require-hashes -r $LockFile..." -ForegroundColor Yellow
$installOutput = & $VenvPip install --require-hashes -r $LockFile 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host $installOutput -ForegroundColor Red
    Write-Error "Hash-locked installation FAILED. Hash mismatch or tampered package detected!"
    exit 1
}
Write-Host "  Hash-locked installation completed with 100% hash verification." -ForegroundColor Green

# Step 5: Dependency graph integrity check & smoke test
Write-Host "[5/5] Running dependency graph and runtime smoke tests..." -ForegroundColor Yellow
$checkOutput = & $VenvPip check 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host $checkOutput -ForegroundColor Red
    Write-Error "pip check found broken or conflicting dependencies!"
    exit 1
}
Write-Host "  pip check: No broken requirements found." -ForegroundColor Green

$smokeOutput = & $VenvPy scripts/smoke_test_runtime.py 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host $smokeOutput -ForegroundColor Red
    Write-Error "Runtime smoke tests FAILED!"
    exit 1
}
Write-Host $smokeOutput

Write-Host "`n======================================================================" -ForegroundColor Cyan
Write-Host "   CI HASH-LOCK VERIFICATION: SUCCESS (PASS)" -ForegroundColor Green
Write-Host "======================================================================" -ForegroundColor Cyan
exit 0

