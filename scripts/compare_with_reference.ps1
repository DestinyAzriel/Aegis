<#
.SYNOPSIS
    Compare AegisRecover recovered output directory against any reference recovery
    tool's exported output directory (by SHA-256 hash, byte size, and filename),
    optionally cross-referenced against a ground-truth fixture manifest.

    Zero reference tool code, signatures, or assets are read or copied.
#>

[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$AegisDir,

    [Parameter(Mandatory = $true)]
    [string]$ReferenceDir,

    [string]$GroundTruthManifest = "",

    [string]$OutMarkdown = "docs\REFERENCE_COMPARISON.md",

    [string]$OutJson = ".tmp\reference_comparison.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$PythonExe = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $PythonExe)) {
    throw "Python interpreter not found at $PythonExe"
}

$ComparePy = Join-Path $RepoRoot "scripts\compare_with_reference.py"
$OutJsonFull = if ([System.IO.Path]::IsPathRooted($OutJson)) { $OutJson } else { Join-Path $RepoRoot $OutJson }
$PyArgs = @($ComparePy, "--aegis-dir", $AegisDir, "--reference-dir", $ReferenceDir, "--out-json", $OutJsonFull)
if ($GroundTruthManifest) {
    $PyArgs += @("--manifest", $GroundTruthManifest)
}
& $PythonExe @PyArgs
if ($LASTEXITCODE -ne 0) {
    throw "Comparison script failed with exit code $LASTEXITCODE"
}
Write-Host "Comparison JSON written to $OutJsonFull"
