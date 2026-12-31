# AegisRecover Pre-Release Gate Checks Matrix

This document tracks all release gates, environmental requirements, and operational verification procedures that require specific administrative privileges, test accounts, or external evidence datasets.

Per Principal Engineer Rules in `AGENTS.md` and the Evidence Rule, claims are strictly categorized:
- **PASS**: Verified in the current environment with direct empirical output.
- **PENDING-needs-elevation**: Requires elevated Administrator privileges (UAC elevation) on the test host.
- **PENDING-needs-second-account**: Requires two distinct local user accounts to verify cross-user isolation.
- **PENDING-needs-real-samples**: Requires real forensic disk images or evidence drives under `AEGIS_REAL_SAMPLES_DIR`.
- **DOWNGRADED**: Claims removed or downgraded in product documentation, truth matrix, and UI contracts.

---

## 1. Release Gate Summary Table

| Gate ID | Subsystem / Feature | Current Status | Responsible Owner | Verification Command | Expected Output / Acceptance Criteria |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **GATE-01** | Windows Service Installation, Start, Stop, Teardown | `PENDING-needs-elevation` | Host Administrator | `powershell -ExecutionPolicy Bypass -File scripts/run_elevated_checks.ps1` | Output reports `Service install/start/stop: PASS` and clean service removal. |
| **GATE-02** | Windows Firewall Outbound Block on Worker Binary | `PENDING-needs-elevation` | Host Administrator | `powershell -ExecutionPolicy Bypass -File scripts/run_elevated_checks.ps1` | Output reports `Firewall rule creation: PASS` and rule verified via `Get-NetFirewallRule`. |
| **GATE-03** | LocalSystem Context Worker Attestation & Execution | `PENDING-needs-elevation` | Host Administrator | `powershell -ExecutionPolicy Bypass -File scripts/run_elevated_checks.ps1` | Output reports `LocalSystem worker run: PASS` with token attestation from SYSTEM context. |
| **GATE-04** | Fast Service Shutdown Timing (< 3.0s) | `PENDING-needs-elevation` | Host Administrator | `powershell -ExecutionPolicy Bypass -File scripts/run_elevated_checks.ps1` | Output reports `Shutdown timing: PASS (< 3.0s)` under real service controller stop. |
| **GATE-05** | Multi-User Cross-Account Token & Pipe Isolation | `PENDING-needs-second-account` | Workstation Admin | `powershell -ExecutionPolicy Bypass -File scripts/test_second_user_cannot_read_token.ps1` | Output reports cross-user access denied on token files and IPC named pipes. |
| **GATE-06** | Real Forensic Evidence Samples Validation | `PENDING-needs-real-samples` | Forensic Examiner | `powershell -ExecutionPolicy Bypass -File scripts/run_real_samples.ps1 -SamplesDir <path>` | Output reports carving precision/recall and decoder validation on real disk images. |
| **GATE-07** | Dependency Hash-Locked Verification (Multi-Platform) | `PASS` | Automated CI / Build Eng | `powershell -ExecutionPolicy Bypass -File tools/verify_lock.ps1` | Clean venv creation, 100% hash verification, all runtime smoke tests pass. |
| **GATE-08** | Runtime Supply-Chain Vulnerability Audit | `PASS` | Automated CI / Security Eng | `python -m pip_audit -r requirements.runtime.lock` | Raw output: `No known vulnerabilities found` (Exit Code 0). |
| **GATE-09** | Sacred Source Media Single Choke Point AST Enforcement | `PASS` | Automated CI / Core Eng | `python -m pytest tests/security/test_no_direct_media_open.py -v` | All source files pass AST check; 0 bypasses outside `ReadOnlyMedia`. |
| **GATE-10** | Worker Confinement & Deliberate Removal Test | `PASS` | Automated CI / Security Eng | `python -m pytest tests/security/test_worker_file_access.py -v` | In-worker isolation verified; deliberate removal test fails on baseline environment. |

---

## 2. Operational Procedures to Close Pending Gates

### Gate 01–04: Elevated Environment Checks (`scripts/run_elevated_checks.ps1`)
**Owner:** Host Administrator (Workstation or CI runner with elevated rights)
**Pre-requisites:** Run from an elevated PowerShell terminal ("Run as Administrator").

**Execution Command:**
```powershell
powershell.exe -ExecutionPolicy Bypass -File "d:\Aegis Al first data recovery system\scripts\run_elevated_checks.ps1"
```

**Actions Executed Automatically:**
1. Audits `.tmp\sandbox_bin` for DLL-hijacking vulnerabilities (verifies no world-writable DACL).
2. Tests Windows Service registration (`AegisRecoverCoreService`), startup, and service communication.
3. Tests service shutdown timing, verifying graceful teardown completes in under 3.0 seconds.
4. Unregisters the test service cleanly (`sc delete AegisRecoverCoreService`).
5. Creates and validates the Windows Advanced Firewall outbound block rule (`AegisRecover Worker Outbound Block`) for `aegis_worker_sandbox.exe`, then removes it.
6. Spawns an elevated worker and queries `ATTESTATION` to verify elevated token privilege reduction.
7. Schedules and triggers an immediate one-shot task running as `NT AUTHORITY\SYSTEM` to launch a confined worker, query attestation, and verify confinement in service context.
8. Generates machine-readable `reports/gate/elevated_checks_report.json` and human-readable `reports/gate/elevated_checks_report.txt`.

---

### Gate 05: Multi-User Cross-Account Isolation (`scripts/test_second_user_cannot_read_token.ps1`)
**Owner:** Workstation Administrator
**Pre-requisites:** A secondary local Windows account.

**Account Setup (One-time):**
```powershell
# Open an elevated PowerShell prompt:
net user AegisTestUser Password123! /add
net localgroup Users AegisTestUser /add
```

**Execution Command:**
```powershell
powershell.exe -ExecutionPolicy Bypass -File "d:\Aegis Al first data recovery system\scripts\test_second_user_cannot_read_token.ps1" -SecondUser "AegisTestUser"
```

**Actions Executed:**
1. Inspects NTFS DACL on the primary user's Aegis data directory (`%LOCALAPPDATA%\AegisRecover`) and `token.dat`.
2. Validates that `Everyone`, `BUILTIN\Users`, and the second user have NO read, write, or traversal permissions.
3. Attempts to read the token file directly as the second user (via runas/impersonation); confirms access denial (`WinError 5`).
4. Verifies DPAPI user-scope encryption: DPAPI blob encrypted by primary user cannot be decrypted by second user even if file contents were leaked.
5. Verifies Named Pipe security descriptor rejects connection requests from foreign security principals.
6. Generates report at `reports/gate/second_user_report.txt`.

**Account Cleanup:**
```powershell
net user AegisTestUser /delete
```

---

### Gate 06: Real Forensic Samples Validation (`scripts/run_real_samples.ps1`)
**Owner:** Lead Forensic Examiner
**Pre-requisites:** Directory of raw test images or NIST CFTT/Digital Forensics samples (e.g. `E:\evidence_samples` or `C:\forensic_images`).

**Execution Command:**
```powershell
powershell.exe -ExecutionPolicy Bypass -File "d:\Aegis Al first data recovery system\scripts\run_real_samples.ps1" -SamplesDir "E:\forensic_images"
```

**Safety & Verification Guarantees:**
1. **Sacred Source Media Preservation:** Opens all images strictly via `ReadOnlyMedia`. Never copies raw evidence files to disk or temporary folders.
2. **Carving Validation:** Evaluates precision, recall, and file boundary accuracy on known test media.
3. **Decoder Agreement:** Validates recovered files using native forensic decoders (Pillow, zlib, zipfile, sqlite3).
4. **Structural Repair Check:** Verifies that corrupt images passing through repair engines produce valid outputs without corrupting intact files.
5. **AI Classifier Audit:** Tests block classifier against real disk structures; outputs block-level confidence distribution.
6. Generates report at `reports/gate/real_samples_report.json` recording specimen hashes and metrics only (no raw data).

---

## 3. Residual Risks & Technical Debt

Per `AGENTS.md` and engineering integrity guidelines, the following real residual risks remain documented:

1. **Medium-IL Worker File Visibility (`ISSUE-020` / `THREAT_MODEL.md §6.2`):**
   Workers run at Medium integrity level under the same user SID as the broker. While workers cannot write outside their scratch directory (`Access is denied`), an exploited parser could read unencrypted files in the user's `Documents`, `Desktop`, and `Downloads`.
   *Residual Risk:* Compromised worker could read user files if an attacker exploits a parsing vulnerability.
   *Mitigation:* Token, audit key, and database are secured with user-only DACLs; worker cannot spawn child processes or open physical drives.

2. **Winsock Network Surface Without Firewall Rule (`ISSUE-021`):**
   Raw `WSASocketW` API calls succeed inside the worker process because Python-level monkeypatching intercepts only `socket.socket()`.
   *Residual Risk:* In developer/test mode where the Windows Service and Windows Firewall outbound rule are not installed, hostile native shellcode could establish outbound network connections.
   *Mitigation:* Production installer configures the host-level Windows Firewall outbound block rule on `aegis_worker_sandbox.exe`.

3. **Bifragment Carver Gap Limitation (`ISSUE-025`):**
   `BifragmentCarver` currently searches from offset 0 of the gap window (`window_data[:tail_len]`).
   *Residual Risk:* Bifragment recovery rate is 0% on specimens where the second fragment is displaced by a non-zero cluster gap.
   *Mitigation:* Feature is strictly designated as **EXPERIMENTAL** in UI copy, `SRS.md`, and `CARVING_COVERAGE.md`.

4. **AI Classifier Interior Block Ambiguity (`MODEL_CARD.md`):**
   Block classification accuracy drops significantly ($F1 < 0.30$) on interior blocks of compressed, encrypted, or unstructured files (`JPEG`, `PNG`, `PDF`, `ZIP`).
   *Residual Risk:* User or carver over-relying on classifier predictions for interior block boundary detection will misclassify data blocks.
   *Mitigation:* Classifier is designated as **FORENSIC HINT ONLY**. `BlockClassifier` now flags these formats with `is_reliable: False` and human-readable guidance.

