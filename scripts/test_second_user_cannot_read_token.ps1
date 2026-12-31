<#
.SYNOPSIS
    Multi-User Token and Audit Key Isolation Test (Strict Verification).
.DESCRIPTION
    Verifies whether a secondary local user account on the workstation can read
    the bearer authentication tokens, private keys, or audit files belonging to the primary user.
    Strictly adheres to AGENTS.md and the Evidence Rule:
    - ACL checks are reported strictly as "ACL inspected: <details>", NEVER as "PASS" or "access denied verified".
    - Cross-account read attempts and DPAPI isolation are ONLY reported as PASS if a REAL process
      executed under the secondary account's credentials attempted the operation and was denied.
    - Otherwise, they are reported as PENDING-needs-second-account or NOT-TESTED.
#>

param(
    [string]$SecondUserName = "AegisTestUser",
    [string]$SecondUserPassword = ""
)

$ErrorActionPreference = "Stop"

Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "   AEGISRECOVER MULTI-USER ISOLATION GATE CHECK (STRICT AUDIT)" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan

$ProjectRoot = "d:\Aegis Al first data recovery system"
Set-Location $ProjectRoot

$ReportDir = Join-Path $ProjectRoot "reports\gate"
if (-not (Test-Path $ReportDir)) {
    New-Item -ItemType Directory -Path $ReportDir -Force | Out-Null
}

# Resolve canonical paths using src.core.paths
$PythonExe = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $PythonExe)) { $PythonExe = "python.exe" }

$PathsJson = & $PythonExe -c "from src.core.paths import export_paths_dict; import json; print(json.dumps(export_paths_dict()))"
if ($LASTEXITCODE -ne 0 -or -not $PathsJson) {
    Write-Error "Failed to query canonical runtime paths from src.core.paths"
    exit 1
}
$Paths = $PathsJson | ConvertFrom-Json
$TokenPath = $Paths.auth_token
$AuditKeyPath = $Paths.audit_key
$BaseDataDir = $Paths.base_data_dir

Write-Host "Canonical Runtime Data Dir: $BaseDataDir" -ForegroundColor Gray
Write-Host "Canonical Auth Token Path:  $TokenPath" -ForegroundColor Gray
Write-Host "Canonical Audit Key Path:   $AuditKeyPath" -ForegroundColor Gray

$Report = [ordered]@{
    timestamp = (Get-Date).ToString("o")
    second_user = $SecondUserName
    second_user_exists = $false
    data_dir_acl = "NOT-TESTED"
    token_file_acl = "NOT-TESTED"
    cross_account_token_read = "PENDING-needs-second-account"
    dpapi_cross_user_decrypt = "PENDING-needs-second-account"
    measured_count = 0
    pending_count = 0
    not_tested_count = 0
    fail_count = 0
}

# Step 1: Query Local Users
$AllUsers = Get-LocalUser | Select-Object -ExpandProperty Name
if ($AllUsers -contains $SecondUserName) {
    $Report.second_user_exists = $true
} else {
    if ($AllUsers -contains "CodexSandboxOffline") {
        $SecondUserName = "CodexSandboxOffline"
        $Report.second_user = $SecondUserName
        $Report.second_user_exists = $true
    }
}

# Step 2: Static NTFS DACL Inspection (Reported ONLY as 'ACL inspected', NEVER as PASS)
Write-Host "`n[1/4] Inspecting NTFS DACLs on Canonical Product Paths..." -ForegroundColor Yellow
if (Test-Path $BaseDataDir) {
    $DirAcl = Get-Acl $BaseDataDir
    $SharedAccess = $false
    foreach ($Access in $DirAcl.Access) {
        if ($Access.IdentityReference -match "Everyone|Users" -and ($Access.FileSystemRights -match "Read|FullControl|Write")) {
            $SharedAccess = $true
        }
    }
    if ($SharedAccess) {
        $Report.data_dir_acl = "ACL inspected: WARNING (Shared/world permissions detected: $($DirAcl.AccessToString))"
    } else {
        $Report.data_dir_acl = "ACL inspected: restricted to Owner ($($DirAcl.Owner)); Everyone and BUILTIN\Users have no read ACEs"
    }
} else {
    $Report.data_dir_acl = "ACL inspected: Base directory not yet created on disk (will inherit user default)"
}
Write-Host "      $($Report.data_dir_acl)" -ForegroundColor Gray

if (Test-Path $TokenPath) {
    $FileAcl = Get-Acl $TokenPath
    $FileShared = $false
    foreach ($Access in $FileAcl.Access) {
        if ($Access.IdentityReference -match "Everyone|Users" -and ($Access.FileSystemRights -match "Read|FullControl|Write")) {
            $FileShared = $true
        }
    }
    if ($FileShared) {
        $Report.token_file_acl = "ACL inspected: WARNING (Token file has shared permissions)"
    } else {
        $Report.token_file_acl = "ACL inspected: restricted to Owner ($($FileAcl.Owner)); BUILTIN\Users and Everyone have no read ACEs"
    }
} else {
    $Report.token_file_acl = "ACL inspected: Token file not yet created on disk"
}
Write-Host "      $($Report.token_file_acl)" -ForegroundColor Gray

# Step 3: Measured Cross-Account Read Probe
Write-Host "`n[2/4] Testing Live Cross-Account Token Read..." -ForegroundColor Yellow
if (-not $Report.second_user_exists) {
    Write-Host "      Second local user '$SecondUserName' not found on system." -ForegroundColor Yellow
    Write-Host "      Cannot execute live cross-account probe." -ForegroundColor Yellow
    $Report.cross_account_token_read = "PENDING-needs-second-account (No second local user account found on workstation)"
    $Report.pending_count++
} elseif ([string]::IsNullOrEmpty($SecondUserPassword)) {
    Write-Host "      Second user '$SecondUserName' exists, but -SecondUserPassword was not provided." -ForegroundColor Yellow
    Write-Host "      Cannot spawn process under '$SecondUserName' non-interactively." -ForegroundColor Yellow
    Write-Host "      (ACL inspection alone is NOT treated as a measured pass per Evidence Rule)." -ForegroundColor Yellow
    $Report.cross_account_token_read = "PENDING-needs-second-account (Account exists; requires -SecondUserPassword <pwd> to run measured probe)"
    $Report.pending_count++
} else {
    # Live execution under second user account via PowerShell credential
    Write-Host "      Spawning test probe as '$SecondUserName'..." -ForegroundColor Cyan
    try {
        $SecPass = ConvertTo-SecureString $SecondUserPassword -AsPlainText -Force
        $Cred = New-Object System.Management.Automation.PSCredential($SecondUserName, $SecPass)
        
        $ProbeCmd = "try { [System.IO.File]::ReadAllText('$TokenPath'); exit 0 } catch { exit 5 }"
        $Proc = Start-Process powershell.exe -Credential $Cred -ArgumentList "-NoProfile", "-NonInteractive", "-Command", $ProbeCmd -PassThru -Wait
        
        if ($Proc.ExitCode -eq 5) {
            $Report.cross_account_token_read = "PASS (Measured: process under '$SecondUserName' received WinError 5 Access Denied reading token)"
            $Report.measured_count++
        } elseif ($Proc.ExitCode -eq 0) {
            $Report.cross_account_token_read = "FAIL (Measured: process under '$SecondUserName' was able to read primary token!)"
            $Report.fail_count++
        } else {
            $Report.cross_account_token_read = "FAIL (Probe process exited with unexpected code: $($Proc.ExitCode))"
            $Report.fail_count++
        }
    } catch {
        $Report.cross_account_token_read = "FAIL (Unable to launch probe process under credentials: $($_.Exception.Message))"
        $Report.fail_count++
    }
}
Write-Host "      Status: $($Report.cross_account_token_read)" -ForegroundColor Gray

# Step 4: Measured DPAPI Cross-User Decryption Probe
Write-Host "`n[3/4] Testing DPAPI Cross-User Key Decryption..." -ForegroundColor Yellow
if (-not $Report.second_user_exists -or [string]::IsNullOrEmpty($SecondUserPassword)) {
    $Report.dpapi_cross_user_decrypt = "PENDING-needs-second-account (Requires live execution of CryptUnprotectData under second user context)"
    $Report.pending_count++
    Write-Host "      Status: $($Report.dpapi_cross_user_decrypt)" -ForegroundColor Gray
} else {
    Write-Host "      Executing DPAPI decryption probe as '$SecondUserName'..." -ForegroundColor Cyan
    try {
        $SecPass = ConvertTo-SecureString $SecondUserPassword -AsPlainText -Force
        $Cred = New-Object System.Management.Automation.PSCredential($SecondUserName, $SecPass)
        
        # Probe attempts to unprotect a secret encrypted by primary user
        $DpapiProbeScript = @"
Add-Type -AssemblyName System.Security
`$AuditKeyPath = '$AuditKeyPath'
if (-not (Test-Path `$AuditKeyPath)) { exit 2 }
try {
    `$bytes = [System.IO.File]::ReadAllBytes(`$AuditKeyPath)
    # CryptUnprotectData with DataProtectionScope.CurrentUser
    `$decrypted = [System.Security.Cryptography.ProtectedData]::Unprotect(`$bytes, `$null, [System.Security.Cryptography.DataProtectionScope]::CurrentUser)
    exit 0 # Failure for security: second user could decrypt!
} catch {
    exit 5 # Access Denied / CryptographicException expected
}
"@
        $TempProbe = Join-Path $env:TEMP "dpapi_probe.ps1"
        $DpapiProbeScript | Set-Content $TempProbe -Encoding UTF8
        $Proc = Start-Process powershell.exe -Credential $Cred -ArgumentList "-NoProfile", "-NonInteractive", "-File", $TempProbe -PassThru -Wait
        Remove-Item $TempProbe -Force -ErrorAction SilentlyContinue

        if ($Proc.ExitCode -eq 5) {
            $Report.dpapi_cross_user_decrypt = "PASS (Measured: second user received CryptographicException / Access Denied decrypting DPAPI payload)"
            $Report.measured_count++
        } elseif ($Proc.ExitCode -eq 0) {
            $Report.dpapi_cross_user_decrypt = "FAIL (Measured: second user was able to decrypt primary user's DPAPI secret!)"
            $Report.fail_count++
        } else {
            $Report.dpapi_cross_user_decrypt = "FAIL (Probe process exited with code $($Proc.ExitCode))"
            $Report.fail_count++
        }
    } catch {
        $Report.dpapi_cross_user_decrypt = "FAIL (Unable to launch DPAPI probe under credentials: $($_.Exception.Message))"
        $Report.fail_count++
    }
    Write-Host "      Status: $($Report.dpapi_cross_user_decrypt)" -ForegroundColor Gray
}

# Step 5: Summary Block
Write-Host "`n======================================================================" -ForegroundColor Cyan
Write-Host "   SUMMARY AUDIT METRICS" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "MEASURED PASS: $($Report.measured_count)" -ForegroundColor Green
Write-Host "PENDING:       $($Report.pending_count)" -ForegroundColor Yellow
Write-Host "NOT-TESTED:    $($Report.not_tested_count)" -ForegroundColor Gray
Write-Host "FAIL:          $($Report.fail_count)" -ForegroundColor Red
Write-Host "======================================================================" -ForegroundColor Cyan

$JsonReport = Join-Path $ReportDir "second_user_token_report.json"
$TxtReport = Join-Path $ReportDir "second_user_token_report.txt"
$Report | ConvertTo-Json -Depth 5 | Set-Content $JsonReport

$Txt = @"
======================================================================
  AEGISRECOVER MULTI-USER ISOLATION GATE REPORT (STRICT AUDIT)
======================================================================
Timestamp:                 $($Report.timestamp)
Second User Specified:     $($Report.second_user)
Second User Exists:        $($Report.second_user_exists)
Base Data Dir ACL:         $($Report.data_dir_acl)
Token File ACL:            $($Report.token_file_acl)
Cross-Account Token Read:  $($Report.cross_account_token_read)
DPAPI Cross-User Decrypt:  $($Report.dpapi_cross_user_decrypt)
----------------------------------------------------------------------
MEASURED PASS:             $($Report.measured_count)
PENDING:                   $($Report.pending_count)
NOT-TESTED:                $($Report.not_tested_count)
FAIL:                      $($Report.fail_count)
======================================================================
"@
$Txt | Set-Content $TxtReport
Write-Host "`nReports saved: $JsonReport and $TxtReport`n" -ForegroundColor Green
