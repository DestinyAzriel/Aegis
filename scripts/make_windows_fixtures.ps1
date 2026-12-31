<#
.SYNOPSIS
    Create 512 MB Windows-formatted VHDX fixtures (FAT32, exFAT, NTFS, plus a
    secondary fragmented/overwritten fixture) using native Windows diskpart and
    Format-Volume, populate via Windows file APIs, delete ~50% via Shift+Delete /
    Recycle Bin, save SHA-256 ground-truth manifests, and dismount/detach.

    MUST run from an elevated (Administrator) PowerShell. VHDX files stay out of git.
#>

[CmdletBinding()]
param(
    [string]$OutDir = "tests\real\vhdx",
    [string]$ManifestDir = "tests\real\manifests",
    [int]$SizeMB = 512
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$principal = [Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Error "PENDING-needs-elevation: This script must run in an Elevated (Administrator) PowerShell."
    Write-Host "Exact command to run as Administrator:"
    Write-Host "  Set-Location '$((Resolve-Path (Join-Path $PSScriptRoot '..')).Path)'"
    Write-Host "  powershell -ExecutionPolicy Bypass -File .\scripts\make_windows_fixtures.ps1"
    exit 5
}

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$PythonExe = Join-Path $RepoRoot ".venv\Scripts\python.exe"
$PopulatePy = Join-Path $RepoRoot "scripts\populate_windows_fixtures.py"
$VhdxRoot = Join-Path $RepoRoot $OutDir
$ManifestRoot = Join-Path $RepoRoot $ManifestDir

New-Item -ItemType Directory -Path $VhdxRoot -Force | Out-Null
New-Item -ItemType Directory -Path $ManifestRoot -Force | Out-Null

function Get-FreeDriveLetter {
    $used = (Get-PSDrive -PSProvider FileSystem).Name
    foreach ($code in [int][char]'Z'..[int][char]'M') {
        $letter = [char]$code
        if ($used -notcontains [string]$letter) {
            return [string]$letter
        }
    }
    throw "No free drive letter available between M and Z."
}

function Build-FixtureVhdx {
    param(
        [string]$Name,
        [string]$FileSystem,
        [bool]$Fragmented = $false
    )

    $vhdxPath = Join-Path $VhdxRoot "${Name}_512mb.vhdx"
    $manifestPath = Join-Path $ManifestRoot "${Name}_manifest.json"
    if (Test-Path $vhdxPath) {
        try { Dismount-DiskImage -ImagePath $vhdxPath -ErrorAction SilentlyContinue } catch {}
        Remove-Item $vhdxPath -Force
    }

    $letter = Get-FreeDriveLetter
    $dpCreate = @"
create vdisk file="$vhdxPath" maximum=$SizeMB type=expandable
select vdisk file="$vhdxPath"
attach vdisk
convert mbr
create partition primary
assign letter=$letter
"@
    $dpCreateFile = Join-Path $env:TEMP "aegis_dp_create_$Name.txt"
    $dpCreate | Set-Content -Path $dpCreateFile -Encoding ASCII
    try {
        & diskpart /s $dpCreateFile | Out-Host
        if ($LASTEXITCODE -ne 0) {
            throw "diskpart create/attach failed for $Name"
        }

        Start-Sleep -Seconds 1
        Format-Volume -DriveLetter $letter -FileSystem $FileSystem -NewFileSystemLabel "AEGIS_$Name" -Force -Confirm:$false | Out-Host

        $extraFlag = if ($Fragmented) { "--fragmented" } else { "" }
        $driveRoot = "${letter}:\"
        if ($Fragmented) {
            & $PythonExe $PopulatePy --root $driveRoot --fs $FileSystem.ToLower() --manifest $manifestPath --fragmented
        } else {
            & $PythonExe $PopulatePy --root $driveRoot --fs $FileSystem.ToLower() --manifest $manifestPath
        }
        if ($LASTEXITCODE -ne 0) {
            throw "Fixture population failed for $Name"
        }

        Write-VolumeCache -DriveLetter $letter -ErrorAction SilentlyContinue
    }
    finally {
        Remove-Item $dpCreateFile -Force -ErrorAction SilentlyContinue
        $dpDetach = @"
select vdisk file="$vhdxPath"
detach vdisk
"@
        $dpDetachFile = Join-Path $env:TEMP "aegis_dp_detach_$Name.txt"
        $dpDetach | Set-Content -Path $dpDetachFile -Encoding ASCII
        try {
            & diskpart /s $dpDetachFile | Out-Host
        }
        finally {
            Remove-Item $dpDetachFile -Force -ErrorAction SilentlyContinue
        }
    }
    Write-Host "Built and detached VHDX fixture: $vhdxPath ($manifestPath)"
}

Build-FixtureVhdx -Name "fat32" -FileSystem "FAT32" -Fragmented $false
Build-FixtureVhdx -Name "exfat" -FileSystem "exFAT" -Fragmented $false
Build-FixtureVhdx -Name "ntfs" -FileSystem "NTFS" -Fragmented $false
Build-FixtureVhdx -Name "fragmented" -FileSystem "NTFS" -Fragmented $true

Write-Host "All Windows VHDX fixtures and manifests created successfully."
