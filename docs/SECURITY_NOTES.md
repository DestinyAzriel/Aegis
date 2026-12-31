# AegisRecover Security Architecture Notes

**Document Version:** 2.10.0  
**Status:** Active  
**Last Updated:** 2026-11-17  
**Scope:** Hardened Security, Untrusted Parsing Containment, Verifiable Integrity, RBAC & Offline Assurance

---

## 1. System Threat Model & Boundary Overview

AegisRecover operates in adversarial forensic environments where:
1. It holds elevated read-only raw disk handles (`\\.\PhysicalDriveX`).
2. It parses hostile data payloads (crafted JPEGs, PNGs, PDFs, ZIP bombs, cyclic filesystems) from suspect drives.
3. It generates evidence that courts and defense auditors must be able to verify independently without trusting the local examiner's station.

Full STRIDE threat modeling, attacker personas, and mitigation mappings are detailed in `docs/THREAT_MODEL.md`.

---

## 2. Hardened Architecture & Security Controls (v2.6.0)

### 2.1 Untrusted Parsing Isolation & Sandbox Broker (`src/core/sandbox/`)
- **Worker/Broker Separation:** The privileged core process owns the raw-disk handle and exclusively serves memory byte slices over IPC. All format parsers (Pillow, pypdf, sqlite3, zlib, zipfile), structural repairers, and ML classifier inference execute inside dedicated worker subprocesses.
- **Windows Job Object Enforcement (`src/core/sandbox/worker_job.py`):**
  - Hard memory cap: $\le 512$ MB (`JOB_OBJECT_LIMIT_PROCESS_MEMORY`).
  - Active process limit: 2 (permits Windows venv python launcher shim while blocking child process spawning).
  - Kill-on-close: terminating the parent or closing the job handle instantly kills all worker processes.
- **Network Isolation (DOWNGRADED — partial):** In worker subprocesses, `socket.socket`, `socket.create_connection`, and `socket.getaddrinfo` are monkeypatched to immediately raise `PermissionError`. This blocks accidental or library-driven Python-level network calls. **Raw Winsock via ctypes (`WSASocketW`) is not intercepted at Python level.** OS-level isolation is provided by a Windows Firewall outbound-block rule on `aegis_worker_sandbox.exe`, installed by the service installer (requires admin elevation). In-process ctypes Winsock calls are blocked only by this Firewall rule. If the service is not installed (developer/test mode), ctypes Winsock is not blocked.
- **Resource-Abuse Pre-checks (`src/core/sandbox/limits.py`):**
  - **Zip Bombs:** Max compression ratio cap (100:1), max uncompressed size (500 MB), entry count cap (20,000).
  - **Image Bombs:** Pillow `MAX_IMAGE_PIXELS = 89_478_485`, pre-decode dimension checks ($\le 16384\times 16384$).
  - **GZIP Inflation:** Max 100 MB stream decompressed output cap.
  - **SQLite Header:** Max 65,536 B page size, max 10,000,000 page count validation.
- **Fault Isolation (NFR-4.1):** A worker crash, hang, or limit breach returns a safe `LIMIT_BREACH` or `CRASHED` response with plain-language messaging, logs an event to the audit log, and never crashes or halts the scan.

### 2.2 Privilege Separation & Windows Service Model (`src/service/windows_service.py`)
- Core engine registers as a Windows Service (`win32serviceutil.ServiceFramework`) named `AegisRecoverCore`.
- Normal client UI (Flutter) and CLI run unelevated without repeated UAC prompts.
- Fast, crash-safe shutdown within 3 seconds (NFR-4.2) releasing all file and disk handles (`test_service_hardening.py`).
- Token files protected at rest via Windows DPAPI (`CryptProtectData`) and strict NTFS ACLs restricting read/write access to the current owner SID (`set_restricted_file_permissions`).

### 2.3 Server-Side Role-Based Access Control (RBAC) (`src/security/rbac.py`)
- Three distinct roles enforced server-side via FastAPI dependency injection:
  1. `admin`: Service configuration, key rotation, lockdown release.
  2. `examiner`: Disk scanning, file carving, structural repair, case reporting.
  3. `auditor`: Read-only access to audit logs, signed manifests, and case verification. **Categorically forbidden from accessing physical devices, initiating scans, or executing repairs.**
- Short-lived, role-scoped cryptographically signed bearer tokens derived from master token.
- Automatic rate limiting with temporary lockout after 5 consecutive authentication failures.

### 2.4 Stateful Production Lockdown Flow (`src/service/lockdown.py`)
- Replaces static release strings with an auditable multi-factor procedure:
  1. `POST /api/lockdown/nonce`: Issues a single-use 60-second random nonce.
  2. `POST /api/lockdown/release`: Requires `admin` role, valid nonce, and administrative security PIN.
  3. Persists lockdown state to disk (`.tmp/lockdown_state.json`) across service restarts until explicitly released.
  4. Releases all handles within 3 seconds (NFR-4.2).

### 2.5 Verifiable Third-Party Audit Logging & Checkpoints (`src/security/audit.py`)
- **Cryptographic Hash Chain:** Every audit event commits to `seq` (strictly monotonic integer), `parent_hash` (previous event hash), UTC ISO 8601 timestamp, monotonic nanosecond clock, actor, role, action, and canonical JSON payload.
- **Ed25519 Signed Checkpoints:** Automatically generated every 50 records and at session close (`seal_session`). Signed with the station's Ed25519 private key.
- **Tamper Detection:** Detects record modification, insertion, deletion, reordering, and truncation.
- **Legacy Compatibility:** Dual HMAC-SHA256 signature calculation verifies historical logs seamlessly.

### 2.6 Standalone Independent Verifier (`tools/aegis_verify.py`)
- Single-file script with zero Aegis dependencies (requires standard Python + `cryptography`).
- Can run on an independent air-gapped forensic or court workstation.
- Validates the entire case folder: audit hash chain, Ed25519 checkpoint signatures, case manifest signature, and physical artifact SHA-256 / BLAKE3 hashes.
- CLI command: `aegisrecover verify-case <case_dir>`.

### 2.7 Key Lifecycle & Privacy Mode Vault (`src/security/keys.py`, `src/security/encryption.py`)
- **Key Management:** Key ID calculation (16-char SHA-256 fingerprint), public key export in PEM format, key rotation with historical archive, and passphrase-encrypted backup export (Argon2id + AES-256-GCM).
- **Model Binary Verification:** Shipped AI model (`fragment_classifier_v1.onnx`) hash verified against `model_metadata.json` before execution. Tampered models are rejected and fall back to heuristic.
- **Privacy Mode Vault:** Integrated AES-256-GCM vault with Argon2id master key derivation, HKDF-SHA256 per-file derivation, guaranteed unique 96-bit nonces, and metadata binding via Additional Authenticated Data (AAD).

### 2.8 Offline Guarantee (CON-04) & Supply Chain
- **Offline Proof:** Continuous automated test (`test_pipeline_zero_outbound_network_guarantee`) verifies that running the full pipeline generates strictly zero non-loopback network calls.
- **Frontend Font Leak Prevention:** `GoogleFonts.config.allowRuntimeFetching = false;` explicitly set in `aegis_forensic_desktop/lib/main.dart`, preventing accidental outbound HTTP requests for font glyphs in air-gapped environments.
- **Supply Chain Security:** CycloneDX SBOM generated in `docs/sbom/cyclonedx-sbom.json`, dependency locking in `docs/sbom/requirements.lock`, hash-locked dependencies in `docs/sbom/requirements.hashes.txt`, and zero dependencies added without documented license audit in `docs/DEPENDENCIES.md`.

### 2.9 Supply Chain & Static Analysis Triage (Prompt 5.1 Hardening)
- **pip-audit Review**: Scanned all installed distributions; vulnerabilities triaged and mitigated:
  1. `pillow 11.3.0`: Multiple image decoder CVEs (76 known). **Mitigation**: Pillow executes strictly inside the confined worker sandbox (Job Object memory cap $\le 512$ MB, active process limit 1, no elevated privileges, no raw-disk handle, kill-on-close, resource pre-checks). Upgrade to 13.0.0 requires major version testing.
  2. `starlette` upgraded from 0.50.0 to **1.10.0** (resolved 10 CVEs).
  3. `fastapi` upgraded from 0.123.4 to **0.163.1** (adds `opentelemetry-api` dependency).
  4. `python-multipart` upgraded from 0.0.29 to **0.0.34** (resolved 6 CVEs).
  5. `aiohttp` upgraded from 3.13.2 to **3.14.5** (resolved 81 CVEs).
  6. `requests` upgraded from 2.32.5 to **2.34.2** (resolved 2 CVEs).
  7. `urllib3`: Upgraded to `2.8.0`, resolving known HTTP chunked transfer and pool vulnerabilities.
  8. `defusedxml`: Used for all untrusted XML parsing (OOXML/ZIP) to prevent XML entity expansion (Billion Laughs) attacks.
  9. **Remaining vulnerable**: `cryptography` 48.0.0 (7 CVEs), `onnx` 1.21.0 (8 CVEs), `pip` 25.3 (10), `anyio` 4.12.0 (2), `certifi` 2025.11.12 (2).
- **Bandit Security Scanner**: Scanned entire `src/` codebase (18,325 lines). **Result: 0 High, 0 Medium vulnerabilities**. All potential issues resolved:
  - Added request timeouts (5.0s–30.0s) to all CLI HTTP requests in `src/cli/main.py` (resolved B113).
  - Enforced `jinja2.Environment(autoescape=True)` in HTML report generation (resolved B701).
  - Replaced `xml.etree.ElementTree` with `defusedxml` in ZIP/OOXML repairs (resolved B314).
  - Sanitized SQLite dynamic table names via double-quote escaping and parameter binding (resolved B608).
  - Explicitly specified `usedforsecurity=False` on non-cryptographic MD5 IDs in `src/core/forensics.py` (resolved B324).
- **Flutter pubspec.lock Audit**: Audited all 73 packages. Only 4 packages possess network capabilities (`dio`, `http`, `web_socket_channel`, `google_fonts`). All HTTP/WS traffic is restricted to loopback `127.0.0.1:8002`. Runtime font fetching disabled.

### 2.10 Classifier & Feature Extraction Hardening (Prompt 5.3)
- **Feature extraction vectorized**: 89-feature computation reduced from 6.64 ms/block to **0.39–0.51 ms/block** (13–17× speedup) via NumPy `bincount`, precomputed dot-product moments, and in-place n-gram counting. Prediction equivalence verified on 305/305 test blocks.
- **New held-out evaluation**: 650 files × 13 classes, 56,462 blocks (512B) / 7,008 blocks (4096B). ONNX model F1=0.49 (512B) / 0.53 (4096B), significantly beating tuned heuristic (95% bootstrap CI lower bound > 0.26). See `ml/MODEL_CARD.md`.
- **Bifragment classifier prior discarded**: 165-specimen A/B test showed no benefit (McNemar p=1.0). Simpler baseline carver preferred.
- **Hash-locked dependencies regenerated**: `docs/sbom/requirements.hashes.txt` updated with current versions and SHA-256 METADATA hashes for all 107 installed packages.

---

## 3. Security Verification Matrix

| Area | Mitigated Risk | Primary Test File | Status |
| :--- | :--- | :--- | :---: |
| **Worker Isolation** | Hostile file parser exploit | `tests/unit/test_sandbox_isolation.py`, `tests/unit/test_in_worker_verification.py` | **PASS (7/7 + 8/8)** |
| **Malicious Corpus** | Zip/image bombs, cyclic MFT | `tests/unit/test_malicious_corpus.py` | **PASS (8/8)** |
| **Service Model** | Repeated UAC prompts, slow shutdown, DACL enforcement | `tests/unit/test_service_hardening.py` | **PASS (9/9)** |
| **RBAC & Lockdown** | Auditor privilege escalation, bypass | `tests/unit/test_rbac_and_lockdown.py` | **PASS (4/4)** |
| **Audit & Vault** | Unverifiable evidence, token tampering | `tests/unit/test_security_audit_and_vault.py` | **PASS (6/6)** |
| **Offline Guarantee** | Data exfiltration, telemetry leak | `tests/unit/test_offline_guarantee_and_hygiene.py` | **PASS (2/2)** |
| **Direct Media Open** | Source media write spoliation | `tests/security/test_no_direct_media_open.py` | **PASS (110 files)** |


### 2.11 Pre-Release Gate Hardening & Final Closures (v2.11.0)
- **Hash-Locked Runtime & Dev Dependencies**:
  - `requirements.runtime.lock` generated via `pip-compile --generate-hashes` containing multi-platform wheel and sdist SHA-256 hashes for all 54 runtime packages.
  - `requirements.dev.lock` generated with `--allow-unsafe` pinning all build and test dependencies.
  - Verified in clean virtual environment (`.tmp\clean_venv`): `pip install --require-hashes` succeeded with 100% hash verification.
  - Automated CI script `tools/verify_lock.ps1` rebuilds test venv and halts on any version or hash drift.
  - `pip-audit -r requirements.runtime.lock`: **0 known vulnerabilities found**.
- **Worker Token Restricting SIDs Experiment**:
  - Evaluated `CreateRestrictedToken` with `SidsToRestrict = [Everyone, BUILTIN\Users, RESTRICTED]`.
  - Result: CPython DLL loader crashes with NTSTATUS `STATUS_DLL_NOT_FOUND` (`0xC0000135`, exit code `3221225781`) due to NT object manager atom table restrictions on CRT and system DLLs.
  - Strictest working configuration maintained: `DISABLE_MAX_PRIVILEGE` + deny-only Admin SID + Job Object `ActiveProcessLimit=1` + memory limit 512MB + dedicated interpreter copy in ACL-hardened directory.
  - In-worker verification suite (`tests/security/test_worker_file_access.py`, 3/3 PASS) asserts choke point enforcement, System32 write denial, and attested caller SID (`S-1-5-21-1597545512-1961116617-369783273-1001`).
- **Classifier Reliability & Measured Limits**:
  - Classes with held-out non-header Macro-F1 $< 0.30$ identified: `["JPEG", "PNG", "PDF", "ZIP_OOXML", "PE_ELF", "OLE2", "ENCRYPTED_RANDOM"]`.
  - Added `unreliable_classes` config in `src/ai/classifier.py`. Predictions for these classes return `is_reliable = False` with explicit note: `"Low reliability: interior block format ambiguous (F1 < 0.30); treat as hint only"`.
  - High reliability classes ($F1 \ge 0.70 - 1.00$): `MP4_MP3`, `SQLITE`, `TEXT`, `CODE_STRUCTURED`, `ZERO_SPARSE`, `GIF_BMP_RAW`.
  - Model classified strictly as a **forensic hint** in `ml/MODEL_CARD.md`.
- **Bifragment Oracle & Realistic Set**:
  - Breakdown analysis (`scripts/analyze_bifragment_oracle.py`) revealed that baseline carver success of 6.06% (10/165) was confined to contiguous controls (10/18 controls succeeded; 0/147 arbitrary-gap specimens due to `window[:tail_len]` gap=0 assumption).
  - Oracle Upper Bound: **65.45%** (108/165) when true gap offsets are known (JPEG: 96.4%, ZIP: 100%, PNG: 0%).
  - Realistic Cluster-Aligned Benchmark (4KB–64KB, in-order): **67.50%** (27/40).
  - Status designated **EXPERIMENTAL** across all specifications and UI contracts.
