# AegisRecover Threat Model (STRIDE)

**Document Version:** 1.0.0  
**Date:** 2026-11-13  
**Status:** Approved & Baselined  
**Scope:** Core privileged service, isolated worker processes, client interface, local storage, cryptographic audit and evidence chain-of-custody.

---

## 1. System Overview & Architecture Context

AegisRecover is a forensic-grade data recovery platform designed for dual operating modes: Simple Mode (unassisted everyday recovery) and Expert Mode (law enforcement, digital forensics, and audit recovery). The architecture divides responsibility across:
1. **Privileged Core Service:** Operates with elevated permissions (e.g. Administrator or LocalSystem) required to acquire raw-disk handles (`\\.\PhysicalDriveX`, block devices) in strictly read-only mode (`ReadOnlyMedia`).
2. **Untrusted Worker Subprocesses:** Isolated worker processes spawned under Windows Job Objects with restricted security tokens. All file format decoders (Pillow, pypdf, sqlite3, zlib, zipfile), structural repairers, and ML inference run exclusively in these workers.
3. **Unelevated Client / CLI:** Desktop UI (Flutter) or CLI (`aegisrecover`) running under unprivileged user context communicating with the privileged service over local IPC (Loopback HTTP or Windows Named Pipes) with role-based access control.
4. **Verifiable Audit & Evidence Store:** Append-only SHA-256 hash chains, Ed25519-signed checkpoints, and standalone verifiable manifests.

```
       +--------------------------------------------------------------+
       |                     Untrusted Scanned Media                  |
       |  (Physical Drive, Raw Image, VMDK, EWF with hostile blocks)  |
       +------------------------------+-------------------------------+
                                      |
                           [ Read-Only I/O only ]
                                      |
+=====================================v=====================================+
| TRUST BOUNDARY 1: Privileged Core (Administrator / LocalSystem)           |
|  - ReadOnlyMedia choke point (AST enforced)                                |
|  - Raw block cache & broker                                                |
|  - Session state, Token auth & RBAC enforcement                            |
|  - Cryptographic Signing Engine (Ed25519 DPAPI-protected)                 |
+==================+====================================+===================+
                   | (Raw byte slices / IPC)            | (REST / Pipe IPC)
                   |                                    |
+==================v==================+   +=============v===================+
| TRUST BOUNDARY 2: Worker Sandbox    |   | TRUST BOUNDARY 3: Client / CLI  |
|  - Windows Job Object (Caps)        |   |  - Unelevated User Context      |
|  - Dropped Admin Token (Restricted) |   |  - Role-scoped Token (Auditor,  |
|  - No Network, Scratch Dir only     |   |    Examiner, Admin)             |
|  - Untrusted Parsers, Repairers,    |   |  - UI / CLI Display             |
|    AI Classifier                    |   +=================================+
+=====================================+
```

---

## 2. Key Assets

| Asset ID | Asset Description | Security Objective | Impact of Compromise |
| :--- | :--- | :--- | :--- |
| **AST-01** | **Source Physical Media / Evidence Image** | Integrity & Availability | Catastrophic spoliation; tainted legal evidence; hardware destruction. |
| **AST-02** | **Recovered / Carved Evidence Artifacts** | Integrity, Confidentiality | False evidence presented in court; loss of victim's private recovered files. |
| **AST-03** | **Ed25519 Signing Keys & HMAC Keys** | Confidentiality & Integrity | Forgery of audit logs, checkpoints, and forensic manifests. |
| **AST-04** | **Audit Trail & Checkpoints** | Non-repudiation, Integrity | Undetected evidence manipulation or deletion of examiner audit events. |
| **AST-05** | **Privileged Core Host Process** | Integrity & Availability | Privilege escalation to SYSTEM; host compromise by malicious files. |
| **AST-06** | **Session Tokens & User Credentials** | Confidentiality | Unauthorized access to scan controls, raw disk reading, or system release. |

---

## 3. Attacker Personas & Threat Profiles

### 1. Attacker Type A: Malicious File on Scanned Media ("Hostile Target")
* **Profile:** A deliberately weaponized filesystem, partition, or embedded file designed to exploit vulnerabilities in recovery tools during automated carving or indexing.
* **Capabilities:** Memory corruption exploits (buffer overflows, heap spraying) targeting C/C++ extensions (zlib, Pillow, sqlite3, pypdf), resource exhaustion bombs (zip bombs, decompression bombs, XML entity expansions, infinite B-tree recursion), and lying metadata headers.
* **Goal:** Execute code within the privileged recovery engine, crash the scanner to prevent evidence recovery, or hang the analysis pipeline.

### 2. Attacker Type B: Local Unprivileged User ("Neighbor User")
* **Profile:** A standard non-administrative user on a shared Windows workstation where AegisRecover service is installed.
* **Capabilities:** Can read standard shared filesystem locations, sniff unencrypted loopback network traffic if unprotected, invoke local IPC endpoints, and attempt to read configuration/token files.
* **Goal:** Elevate privileges to Administrator/SYSTEM via Aegis service IPC, eavesdrop on extracted evidence, or tamper with recovered files belonging to other users.

### 3. Attacker Type C: Other Local Malicious Process ("Malware / Ransomware")
* **Profile:** Untrusted background process running on the host system simultaneously with AegisRecover.
* **Capabilities:** Memory scanning, process injection, handle hijacking, filesystem manipulation in world-writable directories (`%TEMP%`, `C:\ProgramData`).
* **Goal:** Intercept master tokens, inject malicious commands, modify carved files before hash verification, or delete audit logs.

### 4. Attacker Type D: Tampering Examiner ("Dishonest Investigator")
* **Profile:** Authorized examiner or insider who has physical and logical access to AegisRecover and recovered evidence.
* **Capabilities:** Can modify local case directories, edit audit files, selectively delete incriminating artifacts, or alter scan timestamps.
* **Goal:** Conceal spoliation, plant false evidence, or falsify recovery results without detection by independent defense/auditor verification.

### 5. Attacker Type E: Network Attacker ("Remote Attacker")
* **Profile:** Attacker located on the local network (LAN) or Internet.
* **Capabilities:** Port scanning, network packet injection, DNS rebinding, remote API exploitation.
* **Goal:** Reach the AegisRecover API port, execute commands remotely, or exfiltrate evidence data.

---

## 4. Trust Boundaries

1. **TB-01: Scanned Media $\leftrightarrow$ Storage / Parser Layer**  
   All data originating from external media or raw image files must be treated as hostile binary input.
2. **TB-02: Privileged Core $\leftrightarrow$ Sandboxed Parsing Workers**  
   The core service holds elevated disk handles. Workers must never receive raw disk handles, access host network, or execute with elevated privileges.
3. **TB-03: Privileged Service $\leftrightarrow$ Client UI / CLI**  
   Inter-process communication over Loopback HTTP or Named Pipes. Strict authentication, role-based authorization, and schema validation must be enforced on every message.
4. **TB-04: Host System $\leftrightarrow$ Network Interface**  
   AegisRecover is strictly offline-first. No outbound connections are permitted during operational scanning and recovery.
5. **TB-05: Local Storage $\leftrightarrow$ External Third-Party Auditor**  
   Exported case packages, audit logs, and manifests must be verifiable without trusting the machine, OS, or local keys of the examiner.

---

## 5. STRIDE Threat Analysis & Specific Controls

### S — Spoofing

| Threat ID | Threat Description | Attacker Persona | Target Component | Mitigating Control | Verification Test |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **THR-S01** | Unauthorized local process impersonates client to invoke privileged endpoints. | Attacker B, C | Privileged API | Per-launch cryptographically random bearer token stored with restricted Windows ACLs (owner SID only); role-scoped sub-tokens with expiration. | `test_security_auth.py`, `test_rbac_enforcement.py` |
| **THR-S02** | Attacker spoofs audit entries or claims an action was taken by an auditor. | Attacker D | Audit Subsystem | Every audit record commits to actor and role, signed via Ed25519 checkpoint signatures. | `test_audit_chain_tamper.py` |
| **THR-S03** | Malicious replacement of shipped AI classifier model (`classifier.onnx`). | Attacker C, D | AI Classifier | Shipped model cryptographic SHA-256 hash verified against signed hash table before loading. | `test_model_hash_verification.py` |

### T — Tampering

| Threat ID | Threat Description | Attacker Persona | Target Component | Mitigating Control | Verification Test |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **THR-T01** | Accidental or malicious write to the physical source media or evidence image. | System bug, Attacker A | Source Media | Single `ReadOnlyMedia` choke point with OS write-block flags (`GENERIC_READ`, `FILE_SHARE_READ`, `O_RDONLY`); AST enforcement across 100% of codebase. | `test_no_direct_media_open.py`, `test_read_only_media.py` |
| **THR-T02** | Selective deletion, truncation, or reordering of audit events. | Attacker D | Audit Trail | Monotonic sequence counters, SHA-256 hash chaining (`parent_hash`), Ed25519 periodic checkpoints, standalone `aegis_verify.py` verifier. | `test_audit_tamper_detection.py`, `test_standalone_verifier.py` |
| **THR-T03** | Alteration of carved files after extraction before examiner inspection. | Attacker C, D | Recovered Files | Immediate dual hashing (SHA-256 + BLAKE3) upon carving, recorded in signed manifest and encrypted vault (when privacy mode enabled). | `test_manifest_integrity.py`, `test_vault_integrity.py` |
| **THR-T04** | Tampering with lockdown state to bypass administrative emergency hold. | Attacker B, D | Lockdown Service | Lockdown state persisted to disk; release requires `admin` role, re-authentication (PIN/password), and a single-use server nonce. | `test_lockdown_release_flow.py` |

### R — Repudiation

| Threat ID | Threat Description | Attacker Persona | Target Component | Mitigating Control | Verification Test |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **THR-R01** | Examiner denies performing destructive or unauthorized recovery action. | Attacker D | Audit Logger | All actions permanently committed to immutable audit log with monotonic timestamp, wall-clock UTC time, session ID, and actor identity. | `test_audit_non_repudiation.py` |
| **THR-R02** | Defense challenges case evidence integrity in legal proceedings. | Legal Opponent | Case Package | Standalone verification tool (`tools/aegis_verify.py`) runnable on clean independent OS with zero Aegis dependencies to verify complete chain of custody. | `test_standalone_verifier_external.py` |

### I — Information Disclosure

| Threat ID | Threat Description | Attacker Persona | Target Component | Mitigating Control | Verification Test |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **THR-I01** | Unprivileged local user reads recovery tokens or session keys from disk. | Attacker B | Token / Key Storage | Windows DPAPI encryption (`CryptProtectData`) for private keys; explicit NTFS ACLs removing standard users from `.aegisrecover/` directories. | `test_token_storage_acl.py` |
| **THR-I02** | Leakage of sensitive carved data, keys, or tokens in server logs or error responses. | Attacker B, C | Logging & API | Plain-language error messages with no stack traces; automated sanitizer stripping tokens, credentials, and payload bytes from log output. | `test_logging_hygiene.py`, `test_api_error_sanitization.py` |
| **THR-I03** | Unauthorized access to recovered victim files stored on unencrypted analyst disk. | Attacker B, C | Output Storage | Privacy Mode: AES-256-GCM vault with Argon2id key derivation, unique 96-bit IVs, and HKDF per-file key isolation. | `test_vault_roundtrip.py` |
| **THR-I04** | Outbound data exfiltration of recovered files or telemetry over the internet. | Attacker E, Rogue Dependency | Network Layer | Complete offline architecture (CON-04). In worker processes: Python-level `socket.socket` monkeypatched to raise `PermissionError` (blocks accidental/library socket calls). OS-level: Windows Firewall outbound-block rule on `aegis_worker_sandbox.exe` installed at service install time (requires admin; blocks all OS-level outbound from worker exe). **DOWNGRADED from prior claim:** raw Winsock via ctypes (`WSASocketW`) is not intercepted at Python level. In-process ctypes network calls are only blocked by the OS Firewall rule. Zero telemetry dependencies. Continuous offline automated test. | `test_offline_guarantee.py`, `test_in_worker_verification.py::test_deliberate_removal_network_monkeypatch` |

### D — Denial of Service

| Threat ID | Threat Description | Attacker Persona | Target Component | Mitigating Control | Verification Test |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **THR-D01** | Decompression bomb or infinite loop in carved file crashes the privileged engine. | Attacker A | Parsers / Decoders | Worker process isolation (Job Object memory cap $\le 512$ MB, CPU limits, kill-on-close); pre-decode size & ratio caps; hard wall-clock timeouts. | `test_malicious_bombs.py`, `test_worker_isolation.py` |
| **THR-D02** | Cyclic MFT attributes, infinite runlist loops, or corrupted NTFS metadata hang engine. | Attacker A | Filesystem Parsers | Depth limits, visited cluster cycle detection, bounded loop counters, fault isolation (NFR-4.1). | `test_filesystems_fuzz.py`, `test_ntfs_hostile_structures.py` |
| **THR-D03** | API brute-force attack flooding privileged service with unauthorized requests. | Attacker B, C | REST API | Rate limiting on authentication endpoints with progressive lockout penalties. | `test_rate_limiting.py` |

### E — Elevation of Privilege

| Threat ID | Threat Description | Attacker Persona | Target Component | Mitigating Control | Verification Test |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **THR-E01** | RCE in file parser yields SYSTEM/Admin shell via privileged core process. | Attacker A | Worker Subprocesses | Parsers execute in sandboxed subprocesses launched via `CreateProcessAsUserW` under a restricted primary token (`DISABLE_MAX_PRIVILEGE`, deny-only Administrators SID, Medium IL S-1-16-8192 — non-elevated). Workers are assigned to a Windows Job Object (ActiveProcessLimit=1, 512 MB memory cap, kill-on-close). Broker verifies attestation (is_elevated=false, in_job_object=true, no dangerous privs) on each worker spawn and refuses to serve untrusted data to an unconfined worker. Network blocked at Python level; OS-level firewall rule added at service install. Privileged core only exchanges byte ranges. | `test_in_worker_verification.py`, `test_worker_privilege_reduction.py`, `test_malicious_corpus.py` |
| **THR-E02** | Auditor role attempts to initiate disk scans, release locks, or reconfigure service. | Attacker B, D | Service API | Strict server-side RBAC validation on every endpoint via FastAPI dependency injection; client button hiding is never relied upon. | `test_api_rbac_coverage.py` |

---

## 6. Implementation Limitations & Environmental Realities

1. **Windows Restricted Token and Subprocess Spawning:** `spawn_confined_worker_process()` launches worker subprocesses via `CreateProcessAsUserW` under a restricted primary token with `DISABLE_MAX_PRIVILEGE` and deny-only Administrators SID. The token integrity level is Medium (`S-1-16-8192`, non-elevated). `CreateProcessAsUserW` **does not require** `SeAssignPrimaryTokenPrivilege` when the restricted token is derived from the caller's own primary token — ISSUE-017 documented an incorrect premise and has been resolved. Low IL (`S-1-16-4096`) is not used because it causes CPython DLL init failures (`_hashlib`, `_imaging`, `_ctypes` access window station atom tables that carry Medium IL labels). Medium IL combined with `DISABLE_MAX_PRIVILEGE` + deny-only Administrators SID is equivalent in security reduction to Low IL for a non-elevated user, while remaining compatible with the CPython runtime. Workers are confirmed inside a Job Object (`ActiveProcessLimit=1`, 512 MB memory cap, kill-on-close). Broker performs fail-closed attestation on each fresh worker spawn.
2. **Medium-IL Worker File Access Exposure & Restricting SIDs Incompatibility:**
   A time-boxed experiment was conducted to apply **Restricting SIDs** (`CreateRestrictedToken` with `SidsToRestrict = [Everyone, BUILTIN\Users, RESTRICTED]`). The experiment proved that adding Restricting SIDs causes standard CPython runtime initialization to fail with NTSTATUS `STATUS_DLL_NOT_FOUND` (`0xC0000135`, exit code `3221225781`) because Windows NT loader and window station atom tables reject tokens with restricting SIDs on standard CRT/system DLL access checks. Consequently, the strictest working configuration remains:
   - Primary restricted token with `DISABLE_MAX_PRIVILEGE` (only `SeChangeNotifyPrivilege` retained; dangerous privileges stripped).
   - Deny-only `BUILTIN\Administrators` (`S-1-5-32-544`).
   - Job Object containment (`ActiveProcessLimit=1`, 512 MB memory cap, kill-on-close).
   - Dedicated interpreter copy `aegis_worker_sandbox.exe` in ACL-restricted `.tmp\sandbox_bin`.
   
   **Residual File Exposure (Empirically Measured):**
   - The worker runs under the caller's primary user SID (attested: `S-1-5-21-1597545512-1961116617-369783273-1001` in unelevated context) at Medium Integrity Level (`S-1-16-8192`).
   - It **can read** any file accessible to that user SID in the user's profile (`Documents`, `Desktop`, `Downloads`) — verified via `documents_read_result: "allowed (found 46 items)"`.
   - It **cannot write** to any directory outside the designated scratch directory (`write_system32_denied: true`).
   - It **cannot read** other local users' profile folders (`C:\Users\<OtherUser>` access denied).
   - It **cannot write** to source media (enforced at `ReadOnlyMedia` single choke point).
   - It **cannot spawn child processes** (`child_spawn_blocked: true`, error code `1816`).
3. **AppContainer Isolation Infeasibility for CPython:** AppContainer profiles (`CreateAppContainerProfile` with zero capabilities) were empirically evaluated. While lightweight Win32 processes launch successfully, standard CPython binary dependencies require CRT and system DLLs that trigger `STATUS_DLL_NOT_FOUND` (exit code `3221225785`) inside an unprivileged AppContainer sandbox unless extensive system ACL grants are applied. Consequently, Job Object confinement + runtime socket neutralization is the chosen and tested defense-in-depth model.
4. **Network Isolation is Partial in Dev Mode:** Python-level socket patching blocks accidental/library network calls. Raw Winsock via ctypes (`WSASocketW`) is not intercepted at Python level. OS-level mitigation: Windows Firewall outbound-block rule on `aegis_worker_sandbox.exe`, installed by the service installer (requires admin elevation). In developer/test mode without the service installed, ctypes Winsock calls are not blocked. Verified: `raw_winsock_created: true` in VERIFY_CONFINEMENT.
5. **Local Administrator vs. Local Administrator:** On a workstation where an attacker already possesses full local Administrator privileges, OS-level protections between local processes of the same privilege level cannot prevent kernel-level debugging or memory reading. Physical and OS security are prerequisite baselines.
6. **Hardware Write Blockers:** While Aegis enforces OS-level read-only access with zero software writes, firmware-level bugs or malfunctioning USB bridge controllers on source media can theoretically misbehave. True forensically clean ingestion warrants physical hardware write-blockers where available.

