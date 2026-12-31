<#
.SYNOPSIS
    Real Forensic Sample Ingestion and Validation Gate Harness (Strict Audit).
.DESCRIPTION
    Runs independent-decoder verification, carving precision/recall, structural repair,
    and classifier accuracy on real disk samples and loose file folders.
    INVARIANTS:
    - Never copies real sample data into the repository.
    - Emits hashes, metrics, and counts only (zero private content or file names written).
    - Loose files are embedded read-only into an ephemeral carrier image with noise and decoys.
    - Writes report to reports/gate/real_samples_report.json and .txt.
#>

param(
    [string]$SamplesDir = $env:AEGIS_REAL_SAMPLES_DIR
)

$ErrorActionPreference = "Continue"

Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "   AEGISRECOVER REAL SAMPLES FORENSIC HARNESS (STRICT AUDIT)" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan

$ProjectRoot = "d:\Aegis Al first data recovery system"
Set-Location $ProjectRoot

$ReportDir = Join-Path $ProjectRoot "reports\gate"
if (-not (Test-Path $ReportDir)) {
    New-Item -ItemType Directory -Path $ReportDir -Force | Out-Null
}

$Py = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $Py)) { $Py = "python.exe" }

$JsonReport = Join-Path $ReportDir "real_samples_report.json"
$TxtReport = Join-Path $ReportDir "real_samples_report.txt"

if ([string]::IsNullOrWhiteSpace($SamplesDir) -or -not (Test-Path $SamplesDir)) {
    Write-Host "`n[!WARNING] Real samples directory not specified or does not exist." -ForegroundColor Yellow
    Write-Host "Current parameter: '$SamplesDir'" -ForegroundColor Yellow
    Write-Host "To execute with real evidence samples, run:" -ForegroundColor Yellow
    Write-Host "  powershell -ExecutionPolicy Bypass -File scripts\run_real_samples.ps1 -SamplesDir 'D:\path\to\samples'`n" -ForegroundColor Cyan

    $PendingReport = [ordered]@{
        timestamp = (Get-Date).ToString("o")
        samples_dir = $SamplesDir
        status = "PENDING-needs-real-samples (No samples directory specified or found)"
        measured_count = 0
        pending_count = 1
        not_tested_count = 0
        fail_count = 0
    }
    $PendingReport | ConvertTo-Json -Depth 5 | Set-Content $JsonReport

    $Txt = @"
======================================================================
  AEGISRECOVER REAL FORENSIC SAMPLES GATE REPORT (PENDING RUN)
======================================================================
Timestamp:        $($PendingReport.timestamp)
Samples Dir:      $($PendingReport.samples_dir)
Status:           $($PendingReport.status)
----------------------------------------------------------------------
MEASURED PASS:    0
PENDING:          1
NOT-TESTED:       0
FAIL:             0
======================================================================
"@
    $Txt | Set-Content $TxtReport
    Write-Host "Status recorded as PENDING-needs-real-samples: $JsonReport" -ForegroundColor Yellow
    return
}

# Invoke Python Evaluation Engine
$ResolvedDir = (Resolve-Path $SamplesDir).Path
Write-Host "`nEvaluating forensic samples in: $ResolvedDir" -ForegroundColor Yellow
& $Py "scripts/evaluate_real_samples.py" --samples-dir "$ResolvedDir" --output-json "$JsonReport" --output-txt "$TxtReport"
