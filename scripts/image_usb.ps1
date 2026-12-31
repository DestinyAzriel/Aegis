<#
.SYNOPSIS
    Create a forensic read-only raw image (.img) of a physical USB drive or logical volume
    strictly through AegisRecover's ReadOnlyMedia abstraction, with SHA-256 verification.

.EXAMPLE
    .\scripts\image_usb.ps1 -SourcePath "\\.\E:" -OutImage "tests\real\usb_images\usb_e.img"
    .\scripts\image_usb.ps1 -SourcePath "\\.\PhysicalDrive1" -OutImage "tests\real\usb_images\usb_disk1.img"
#>

[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$SourcePath,

    [Parameter(Mandatory = $true)]
    [string]$OutImage,

    [int]$ChunkSizeBytes = 1048576
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$PythonExe = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $PythonExe)) {
    throw "Python venv interpreter not found at $PythonExe"
}

$OutResolved = [System.IO.Path]::GetFullPath((Join-Path $RepoRoot $OutImage))
if ([System.IO.Path]::IsPathRooted($OutImage)) {
    $OutResolved = $OutImage
}
$OutDir = Split-Path -Parent $OutResolved
if (-not (Test-Path $OutDir)) {
    New-Item -ItemType Directory -Path $OutDir -Force | Out-Null
}
$ManifestPath = "$OutResolved.manifest.json"

Write-Host "Imaging $SourcePath -> $OutResolved via ReadOnlyMedia (read-only)..."
$Code = @"
import json, sys
from pathlib import Path
from src.core.reader import image_media_verified

src, dst, manifest, chunk = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
info = image_media_verified(src, dst, chunk_size=chunk)
Path(manifest).write_text(json.dumps(info, indent=2), encoding="utf-8")
print(json.dumps(info, indent=2))
if not info.get("hash_verified"):
    sys.exit(2)
"@

Push-Location $RepoRoot
try {
    & $PythonExe -c $Code $SourcePath $OutResolved $ManifestPath $ChunkSizeBytes
    if ($LASTEXITCODE -ne 0) {
        throw "Imaging failed with exit code $LASTEXITCODE"
    }
    Write-Host "Saved raw image: $OutResolved"
    Write-Host "Saved hash manifest: $ManifestPath"
}
finally {
    Pop-Location
}
