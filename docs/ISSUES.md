# Known Issues and Technical Debt

This document tracks defects, limitations, and anomalies discovered during engineering reviews and test runs, per Principal Engineer Non-Negotiable #6.

---

### [ISSUE-001] `tests/test_full_pipeline.py` Fails When Live Backend Is Not Running
- **Discovered:** 2026-11-07
- **Severity:** Medium
- **Location:** `tests/test_full_pipeline.py` (line 55-58)
- **Description:**
  `tests/test_full_pipeline.py` attempts to connect directly via `httpx.Client(base_url="http://127.0.0.1:8002")`. If the backend process is not pre-launched (e.g. via `run_backend_admin.bat`), all 13 tests fail with `WinError 10061 (Connection Refused)` rather than detecting server availability or using FastAPI `TestClient` / lifespan fixtures, or skipping gracefully with an informative message.
- **Recommended Remediation:**
  Add a healthcheck probe fixture that either starts an in-process TestClient / background server instance or marks tests as skipped if port 8002 is unreachable.

---

### [ISSUE-002] Deprecation Warnings in `src/service/server.py`
- **Discovered:** 2026-11-07
- **Severity:** Low
- **Location:** `src/service/server.py` (lines 208, 514)
- **Description:**
  - `@app.on_event("startup")` is deprecated in FastAPI/Starlette in favor of async lifespan context managers.
  - `datetime.datetime.utcnow()` is deprecated in Python 3.12+ and scheduled for removal in future Python versions; should use `datetime.datetime.now(datetime.timezone.utc)`.
- **Recommended Remediation:**
  Refactor startup/shutdown handlers to FastAPI lifespan context managers and migrate `utcnow()` calls to `now(timezone.utc)`.

---

### [ISSUE-003] Direct Unbuffered `open(path, "rb")` Calls Bypassing Single Choke Point
- **Discovered:** 2026-11-07
- **Resolved:** 2026-11-09
- **Status:** RESOLVED
- **Severity:** Critical (Forensic Integrity)
- **Location:** `src/core/scanner.py`, `src/core/reader.py`, `src/core/partition.py`, `src/core/fragmenter.py`, `src/service/server.py`
- **Description:**
  Multiple core modules open disk images and device paths directly using standard built-in `open(..., 'rb')` or OS handles without routing through a single `ReadOnlyMedia` abstraction. This violates the non-negotiable rule that source media access must be enforced at exactly ONE choke point.
- **Remediation & Evidence:**
  1. Built the unified media access layer `src/core/media/` (`ReadOnlyMedia`, `PhysicalDriveMedia`, `RawImageMedia`, `SegmentedRawMedia`, `MemoryMedia`, `open_media()`).
  2. Migrated all source media operations in `scanner.py`, `reader.py`, `partition.py`, `fragmenter.py`, and `server.py` through `open_media()`.
  3. Proved write prohibition: `ReadOnlyMedia` raises `AttributeError` on any write, truncate, or flush operation.
  4. Created static AST guard `tests/security/test_no_direct_media_open.py` scanning all 57 Python source files in `src/` to ensure no source paths are opened directly outside `src/core/media/` and allowlisted destination writers.
  5. Verified: 35/35 tests in `test_media_layer.py` passing; 9/9 tests in `test_partition.py` passing; 57/57 checks in `test_no_direct_media_open.py` passing; 134/134 full test suite passing.


---

### [ISSUE-004] File Handle Leak on Scanned Media Prevents Teardown and Cleanup
- **Discovered:** 2026-11-07
- **Severity:** High
- **Location:** `src/service/server.py` (scan thread file descriptor lifecycle), `tests/test_full_pipeline.py` (line 52)
- **Description:**
  After completing a disk scan, the background scanning thread in `server.py` does not explicitly close or release file handles to the source disk image. At test session teardown, `os.remove(TEST_IMAGE_PATH)` triggers `PermissionError: [WinError 32] The process cannot access the file because it is being used by another process`.
- **Recommended Remediation:**
  Wrap all disk image and device readers in deterministic context managers or `finally` blocks that ensure immediate `.close()` upon scan completion, failure, or cancellation.

---

### [ISSUE-005] False-Positive Passing Tests in `tests/api_contract_test.py`
- **Discovered:** 2026-11-07
- **Severity:** High (Integrity of Verification)
- **Location:** `tests/api_contract_test.py` (lines 12-22, 27-36, 45-50)
- **Description:**
  Test functions catch `Exception` and return `False` rather than asserting or allowing exceptions to fail the test. Pytest flags this with `PytestReturnNotNoneWarning`, and treats returned booleans as test passes. When the backend is offline, tests print failure messages to stdout but pytest records them as `PASSED`.
- **Recommended Remediation:**
  Remove `try/except: return False` blocks. Use direct pytest `assert` statements.

---

### [ISSUE-006] Zero Automated Test Coverage in Flutter Desktop Frontend
- **Discovered:** 2026-11-07
- **Severity:** High
- **Location:** `aegis_forensic_desktop/test/widget_test.dart`
- **Description:**
  `widget_test.dart` has its entire test body commented out. Running `flutter test` outputs "No tests ran. No tests were found." and exits with code 1.
- **Recommended Remediation:**
  Implement widget, provider, and unit tests for Riverpod state management, navigation, and API service error handling.

---

### [ISSUE-007] 147 Dart Analysis Issues in Frontend Client
- **Discovered:** 2026-11-07
- **Severity:** Medium
- **Location:** `aegis_forensic_desktop/lib/`
- **Description:**
  `dart analyze` reports 147 issues (20 warnings, 127 info notices), including dead code in `artifacts_view.dart`, unused imports across 6 files, and deprecated `withOpacity()` usages.
- **Recommended Remediation:**
  Clean up unused imports, remove dead null-aware expressions, and migrate `.withOpacity()` to `.withValues()`.

---

### [ISSUE-008] 91 Non-Strict and 359 Strict Mypy Errors in Python Core
- **Discovered:** 2026-11-07
- **Severity:** High
- **Location:** `src/service/server.py`, `src/core/`, `src/ai/`
- **Description:**
  Static type checking fails with 91 errors (non-strict) and 359 errors (strict). Critical defects include duplicate endpoint functions in `server.py` (`get_system_stats`, `get_job_status`, `get_session_manifest`, `get_artifact_preview`, `websocket_endpoint`), undefined local variables (`job_id`, `device_path`, `asyncio` on lines 1876-1902), and Windows-incompatible `os.getuid()` on line 3013.
- **Recommended Remediation:**
  Deduplicate routing functions, fix variable bindings, eliminate `os.getuid()` in favor of cross-platform identity checks, and add strict typing annotations.

---

### [ISSUE-009] Missing Machine Learning Artifact `classifier.onnx`
- **Discovered:** 2026-11-07
- **Severity:** High (Contract Gap)
- **Location:** `src/ai/classifier.py` (lines 89-98)
- **Description:**
  The claimed `classifier.onnx` model file does not exist anywhere in the repository. `src/ai/classifier.py` contains placeholder logic returning label `"unknown"` with a comment `# This is a placeholder logic as we don't have the label map`.
- **Recommended Remediation:**
  Train or supply the real ONNX fragment classifier model with feature weights, label maps, and unit test with validation datasets.

---

### [ISSUE-010] [RESOLVED - v2.4.0] High False Positive Rate from Low-Entropy Signatures
- **Discovered:** 2026-11-07
- **Resolved:** 2026-11-10
- **Status:** RESOLVED
- **Severity:** Medium
- **Location:** `src/core/scanner.py`, `src/core/carving/signatures.py`, `src/core/carving/formats/`
- **Description:**
  Empirical benchmarking on synthetic disk images revealed a 46.2% precision (53.8% false positives). Short 4-byte signatures for `ICO` (`\x00\x00\x01\x00`) and `TTF` (`\x00\x01\x00\x00`), and 2-byte signatures like `BM` and `MZ`, triggered inside arbitrary binary headers without secondary structure verification.
- **Remediation & Evidence:**
  1. Built dedicated structural validators in `src/core/carving/formats/` for BMP (verifying DIB headers, stride, dimensions), PE (verifying `e_lfanew` pointer bounds and COFF section tables), SQLite, JPEG, PNG, GIF, PDF, ZIP, and others.
  2. Flagged ambiguous headers with `is_ambiguous = True` and lower base confidence (0.50).
  3. Validated on ground-truth fixture with false-header decoys in `tests/unit/test_carving_accuracy.py`: achieved **100.0% precision** (0 false positives from decoys) and **100.0% recall**. Baseline stored in `docs/carving_baseline.json`.

---

### [ISSUE-011] Missing Tests and Stubbed Logic in Structural File Repairers
- **Discovered:** 2026-11-07
- **Severity:** Medium
- **Location:** `test_repairers.py` (0 bytes), `src/core/repairers/`
- **Description:**
  The root `test_repairers.py` file is completely empty (0 bytes). Existing repairers (`jpeg_repairer.py`, `png_repairer.py`, etc.) perform simplistic signature prepending rather than true structural reconstruction (e.g. DHT Huffman tables or PDF xref reconstruction).
- **Recommended Remediation:**
  Implement rigorous unit tests in `tests/unit/test_repairers.py` with real corrupted file fixtures and enhance structural repair algorithms.

---

### [ISSUE-012] [RESOLVED - P0 Hotfix] Insecure Storage of Cryptographic Audit and Manifest Keys
- **Discovered:** 2026-11-07
- **Severity:** High (Forensic Security)
- **Location:** `src/security/audit.py` (line 19), `src/security/manifest_signer.py` (line 110)
- **Description:**
  - `audit.py` hardcodes the HMAC signing key (`HMAC_KEY = b"AEGIS_TAMPER_RESISTANT_AUDIT_KEY_2025"`) directly in source code.
  - `manifest_signer.py` writes private Ed25519 signing keys to disk using `serialization.NoEncryption()`.
- **Recommended Remediation:**
  Store HMAC and private keys in Windows DPAPI / credential vaults or require password-protected PKCS#8 encryption (`BestAvailableEncryption`).

---

### [ISSUE-013] [RESOLVED - P0 Hotfix] Unauthenticated Privileged REST API Endpoints
- **Discovered:** 2026-11-07
- **Severity:** Critical
- **Location:** `src/service/server.py`
- **Description:**
  Except for `POST /system/lockdown` (which checks a hardcoded token string), none of the privileged endpoints (`/api/jobs`, `/device/{id}/read`, `/api/artifacts/{id}/restore`, `/api/cases`) enforce token or bearer authentication. Any process bound to the host port has unrestricted control over physical disk scanning and evidence access.
- **Recommended Remediation:**
  Implement FastAPI security dependencies (`HTTPBearer` or API Key header) enforcing session tokens on all operational endpoints.

---

### [ISSUE-014] [RESOLVED - P0 Hotfix] Path Traversal and Arbitrary File Launch in System Endpoints
- **Discovered:** 2026-11-07
- **Severity:** Critical
- **Location:** `src/service/server.py` (lines 1768, 3750)
- **Description:**
  - `POST /api/artifacts/{artifact_id}/restore` joins `dest_dir` with unvalidated `original_filename`, allowing relative path traversal (`../../`).
  - `POST /system/open_folder` calls `os.startfile(abs_path)` on arbitrary user-provided paths without validating whether the path is a directory, potentially executing arbitrary local binaries.
- **Recommended Remediation:**
  Sanitize filenames using `os.path.basename` and reject paths containing path traversal components. Ensure `open_folder` validates that target paths are strictly confirmed directories inside approved locations.

---

### [ISSUE-015] Scan Checkpoint and Resumption Capability Is Completely Absent
- **Discovered:** 2026-11-07
- **Severity:** Medium
- **Location:** `src/service/server.py`, `src/core/session.py`, `src/core/scanner.py`
- **Description:**
  The system does not serialize scan sector checkpoints or implement resume functionality. A cancelled or killed scan loses its sector position and cannot be resumed from the last confirmed sector.
- **Recommended Remediation:**
  Add a `scan_checkpoints` table in `sessions.db` persisting LBA offset every $N$ sectors, and add a `/api/jobs/{job_id}/resume` endpoint.

---

### [ISSUE-016] [RESOLVED] Monolithic Filesystem Parsing Inlined in `server.py` Bypassing Media Layer
- **Discovered:** 2026-11-09
- **Resolved:** 2026-11-10
- **Status:** RESOLVED
- **Severity:** High (Architectural Decoupling & Read-Only Media Integrity)
- **Location:** `src/service/server.py` (lines 2530–2886)
- **Description:**
  `server.py` contained ~356 lines of monolithic, hand-rolled MFT and FAT parsing code that called `open(device_path, 'rb')` directly, bypassing the `ReadOnlyMedia` single choke point. The code lacked torn sector detection (USA fixups), signed relative runlist validation, LFN checksum checks, and persistent indexing for large volume hierarchies.
- **Remediation & Evidence:**
  1. Built modular `src/core/filesystems/` package (`model.py`, `base.py`, `detect.py`, `index.py`, `recoverability.py`, `service.py`, `ntfs/`, `fat/`, `ext4/`, `apfs/`).
  2. Routed every source media read through `open_media()` (tested and guarded by AST check `tests/security/test_no_direct_media_open.py`).
  3. Replaced inlined parsing functions in `server.py` with thin adapters and added 5 new REST endpoints (`/api/sessions/{id}/fs/volumes`, `/children`, `/node/{id}`, `/timeline`, `/restore`).
  4. Tested and verified: 475+ dedicated unit, fuzz, ground-truth, and API tests passing; 637/637 tests passing across the entire test suite. Measured throughput: 41,769 NTFS nodes/sec and 7,691 SQLite indexed nodes/sec.

---

### [ISSUE-017] [RESOLVED - v2.9.0] Sandbox Worker Token Launch via `CreateProcessAsUser`
- **Discovered:** 2026-11-14
- **Resolved:** 2026-11-16
- **Status:** RESOLVED
- **Severity:** Low (Platform Constraint)
- **Location:** `src/core/sandbox/worker_job.py`, `src/core/sandbox/broker.py`
- **Description:**
  Initial investigation incorrectly concluded that `CreateProcessAsUserW` requires `SeAssignPrimaryTokenPrivilege` from the caller. This conclusion was based on `CreateProcessWithTokenW` semantics, which is a different API.
- **Resolution:**
  Empirically refuted. `CreateProcessAsUserW` **works from an unelevated user process** when the restricted token is derived from the caller's own primary token. `SeAssignPrimaryTokenPrivilege` is only required when assigning a *foreign* token from another logon session.
  - **Implemented launch sequence:** `OpenProcessToken(caller)` -> `CreateRestrictedToken(DISABLE_MAX_PRIVILEGE, deny Administrators SID)` -> `SetTokenInformation(TokenIntegrityLevel = Medium, S-1-16-8192)` -> `CreateProcessAsUserW(CREATE_SUSPENDED | CREATE_NO_WINDOW | CREATE_UNICODE_ENVIRONMENT)` -> `AssignProcessToJobObject` -> `ResumeThread`. Verified working in unelevated context.
  - **Low IL (S-1-16-4096) infeasibility:** Setting IL to Low causes CPython DLL init failures (`_hashlib`, `_imaging`, `_ctypes`) because those DLLs access window station atom tables carrying Medium IL labels. Using Medium IL (`S-1-16-8192`) is non-elevated and combined with `DISABLE_MAX_PRIVILEGE` + deny-only Admin SID provides the correct security reduction without DLL init failures.
  - **Live-verified worker attestation:** Worker sends `ATTEST` command on startup; broker verifies `is_elevated=false`, `in_job_object=true`, absence of dangerous privileges. Fail-closed: attestation failure raises `ProcessIsolationError`.
  - Verified by: `tests/unit/test_in_worker_verification.py` (8 tests, all PASS).

---
### [ISSUE-018] Deprecation of `datetime.datetime.utcnow()` Across Core and Service Modules
- **Discovered:** 2026-11-14
- **Severity:** Low
- **Location:** `src/service/server.py`, `src/core/session.py`, `src/security/audit.py`
- **Description:**
  Python 3.12 deprecates `datetime.datetime.utcnow()` in favor of timezone-aware UTC timestamps (`datetime.datetime.now(datetime.timezone.utc)`). Multiple legacy calls emit `DeprecationWarning` during test execution.
- **Recommended Remediation:**
  Batch replace all instances with `datetime.datetime.now(datetime.timezone.utc).isoformat()` or custom monotonic UTC helper.

---

### [ISSUE-019] FastAPI `@app.on_event` and Pydantic v2 `.dict()` Deprecation Warnings
- **Discovered:** 2026-11-14
- **Severity:** Low
- **Location:** `src/service/server.py`
- **Description:**
  FastAPI and Starlette have deprecated `@app.on_event("startup")` and `@app.on_event("shutdown")` in favor of lifespan async context managers. Additionally, Pydantic v2 marks `Model.dict()` deprecated in favor of `Model.model_dump()`.
- **Recommended Remediation:**
  Refactor server lifecycle into a `lifespan` context manager and update Pydantic model serialization calls to `model_dump()`.


---

### [ISSUE-020] Medium-IL Worker Can Read Entire User Profile
- **Discovered:** 2026-11-17
- **Severity:** Medium (Privacy / Confidentiality)
- **Location:** `src/core/sandbox/worker_job.py`, `src/core/sandbox/broker.py`
- **Description:**
  Workers run at Medium integrity level under the same user SID as the broker. VERIFY_CONFINEMENT confirms: `documents_read_result: "allowed (found 46 items)"`. An exploited parser could read (but not modify) the user's Documents, Desktop, Downloads, etc.
- **Mitigations in Place:**
  - Workers cannot write outside scratch directory.
  - Workers cannot access other users' profile folders.
  - Workers cannot escalate privileges or spawn child processes.
  - Broker performs fail-closed attestation on each worker spawn.
- **Recommended Remediation:**
  Run workers under a dedicated low-privilege service account SID with explicit DACL grants limited to scratch directory and read-only runtime paths. Alternatively, resolve Low-IL CPython DLL init issues or extend AppContainer with explicit ACL grants.

---

### [ISSUE-021] Raw Winsock Not Blocked Without Service Firewall Rule
- **Discovered:** 2026-11-17
- **Severity:** Medium (Network Isolation)
- **Location:** `src/core/sandbox/worker.py`, `src/core/sandbox/broker.py`
- **Description:**
  VERIFY_CONFINEMENT shows `raw_winsock_created: true` — ctypes-level `WSASocketW` calls succeed inside the worker. The Python-level socket monkeypatch only blocks `socket.socket()` calls. The OS-level Windows Firewall outbound-block rule on `aegis_worker_sandbox.exe` is installed by the service installer but requires admin elevation. In developer/test mode without the service installed, all outbound network traffic from the worker is unblocked at the OS level.
- **Recommended Remediation:**
  Investigate AppContainer with selective DLL ACL grants for CPython, or use a Windows Filtering Platform (WFP) callout driver to block outbound traffic from processes inside the sandbox Job Object.

---

### [ISSUE-022] Stale requirements.hashes.txt After Package Upgrades
- **Discovered:** 2026-11-17
- **Resolved:** 2026-11-17
- **Status:** RESOLVED
- **Severity:** Low
- **Location:** `docs/sbom/requirements.hashes.txt`
- **Description:**
  After upgrading fastapi, starlette, aiohttp, python-multipart, and requests, the hash-locked dependency file was stale (pinning old versions). `pip install --require-hashes` would fail with hash mismatches.
- **Remediation:**
  Regenerated `docs/sbom/requirements.hashes.txt` with current installed versions and SHA-256 METADATA hashes for all 107 packages. Duplicate SQLAlchemy entries (1.4.54 and 2.0.50) removed.

---

### [ISSUE-023] Bifragment Classifier Prior Provides No Measurable Benefit
- **Discovered:** 2026-11-17
- **Severity:** Low (Performance)
- **Location:** `src/core/carving/bifragment.py`
- **Description:**
  Large-scale A/B evaluation (165 specimens, 55 each JPEG/PNG/ZIP) with adversarial decoys showed identical success rates for Carver A (baseline) and Carver B (classifier prior). McNemar p=1.0, no significant difference. Classifier prior adds ~0.6ms latency per specimen.
- **Remediation:**
  Classifier prior discarded from bifragment reassembly. TRUTH_MATRIX, MODEL_CARD, and REPAIR_COVERAGE updated.

---

### [ISSUE-024] Restricting SIDs Cause STATUS_DLL_NOT_FOUND (0xC0000135) and 0xC06D007E in CPython Runtime
- **Discovered:** 2026-11-18
- **Severity:** Medium (Sandbox Confinement)
- **Status:** CLOSED (Strictest Working Configuration Documented)
- **Location:** `src/core/sandbox/broker.py`, `scripts/test_restricting_sids_experiment.py`
- **Description:**
  Attempting to add Restricting SIDs (`CreateRestrictedToken` with `SidsToRestrict`, e.g., `Everyone`, `BUILTIN\Users`, `RESTRICTED`) to isolate the worker from user profile directories causes CPython processes to fail immediately upon spawn with exit code `3221225781` (`0xC0000135`, `STATUS_DLL_NOT_FOUND`). Windows NT object manager and user atom tables enforce secondary access checks against the restricting SIDs on basic system and C-runtime DLL loading.
  Deep retry confirmed: Granting `BUILTIN\Users` to the Python directory allows the process to spawn and blocks access to user profile folders (`PermissionError`), but `_ctypes` fails with internal error, and heavy C-extensions (`numpy`, `onnxruntime`) crash with `0xC06D007E` (Visual C++ delay-load exception during native thread/math runtime initialization).
- **Strictest Working Mitigation:**
  Use `DISABLE_MAX_PRIVILEGE` + deny-only Admin SID + Job Object `ActiveProcessLimit=1` + 512 MB memory limit + dedicated `aegis_worker_sandbox.exe` in ACL-restricted directory (`.tmp\sandbox_bin`). Attested User SID matches launching account (`S-1-5-21-...-1001`), Medium IL (`S-1-16-8192`).
- **Recommended Remediation:**
  Run the Aegis service under a dedicated local service account (e.g. `NT SERVICE\AegisRecoverWorker`) or configure specific object security descriptors on the Python installation directory before applying restricting SIDs.

---

### [ISSUE-025] BifragmentCarver Assumes Contiguous Tail Start (window_data[:tail_len])
- **Discovered:** 2026-11-18
- **Severity:** Medium (Carving Capability)
- **Status:** RESOLVED / MITIGATED (Sliding Gap Search Implemented; Feature Retained as EXPERIMENTAL)
- **Location:** `src/core/carving/bifragment.py`, `tests/unit/test_bifragment_large_scale.py`
- **Description:**
  Evaluation of 165 bifragment specimens showed Carver A and B succeeded on only 6.06% (10/165) of specimens. Root-cause analysis via `scripts/analyze_bifragment_oracle.py` revealed that `BifragmentCarver._find_tail()` sliced the search window using `window_data[:tail_len]`, starting candidate evaluation at offset 0 of the gap window (assuming gap size = 0). Consequently, for all 147 true fragmented specimens (`gap > 0`), the carver succeeded on 0/147 (0.0%). All 10 successes came from the 18 non-fragmented controls (10/18 = 55.6%).
  Additionally, a CRC construction bug in `generate_png_specimen()` was identified that caused PNG oracle to report 0%.
- **Remediation Applied:**
  1. Fixed PNG padding chunk CRC in `test_bifragment_large_scale.py`, raising PNG oracle from 0% to 100% and total oracle to 100.00% (165/165).
  2. Implemented sliding sector- and cluster-aligned gap search (`_iter_candidate_gap_offsets`) in `src/core/carving/bifragment.py`.
  3. Live carver on realistic cluster-aligned specimens increased from 0.00% to 72.50% (29/40).
  4. Feature remains classified as **EXPERIMENTAL** in all documentation and UI contracts (below 80% threshold).

---

### [ISSUE-026] [RESOLVED - v2.13.0] Unbounded Memory Growth in `ThumbnailCache`
- **Discovered:** 2026-11-23
- **Resolved:** 2026-11-23
- **Status:** RESOLVED
- **Severity:** Medium (Memory Ceiling / Performance)
- **Location:** `aegis_forensic_desktop/lib/services/thumbnail_cache.dart`, `test/thumbnail_cache_test.dart`
- **Description:**
  `ThumbnailCache` in the Flutter desktop client stored decoded image memory bytes in an unbounded `Map<String, Uint8List>`. In forensic scans containing tens of thousands of image artifacts, loading thumbnails without an eviction policy (LRU) could violate the $\le$ 1.5 GB memory ceiling.
- **Remediation & Evidence:**
  1. Implemented a bounded Least-Recently-Used (LRU) cache using `LinkedHashMap<String, Uint8List>` with strict `maxEntries` (500 items default) and `maxBytes` (50 MB default) budgets.
  2. Cache accesses via `get()` or `getOrFetch()` move entries to the most-recently-used position.
  3. Added deduplication of in-flight asynchronous HTTP requests to prevent concurrent redundant fetches for the same thumbnail.
  4. Created unit test suite in `test/thumbnail_cache_test.dart` (6 passed) verifying entry count eviction, byte capacity eviction, recency refresh, in-flight deduplication, and memory release on clear.



---

### [ISSUE-027] [RESOLVED] `test_simple_recovery_ground_truth_e2e` Expects `image/png` But Thumbnail Endpoint Returns `image/jpeg`
- **Discovered:** 2026-11-25
- **Resolved:** 2026-12-01
- **Status:** RESOLVED
- **Severity:** Low (Test Expectation Mismatch)
- **Location:** `tests/integration/test_simple_recovery_e2e.py:147,154`, `src/service/simple_recovery_api.py`
- **Description:**
  `test_simple_recovery_ground_truth_e2e` previously asserted `content-type == "image/png"`, whereas real photo thumbnails/previews return `image/jpeg` and fallback placeholders return `image/png`.
- **Remediation:**
  Updated `tests/integration/test_simple_recovery_e2e.py` assertions for thumbnail and preview `content-type` to accept `("image/png", "image/jpeg")`.

---

### [ISSUE-028] [OPEN] `AuditLogger.log_event` Method Mismatch in Simple Mode Restore Audit Call
- **Discovered:** 2026-12-04
- **Status:** OPEN
- **Severity:** Low (Audit log warning during restore)
- **Location:** `src/service/simple_recovery_api.py:2589`, `src/security/audit.py`
- **Description:**
  During Simple Mode `POST /api/recoveries/{id}/restore`, calling `AuditLogger().log_event("RECOVERY_RESTORE", ...)` logs warning `Audit log entry failed: 'AuditLogger' object has no attribute 'log_event'`. Observed outside current Part A recovery scope during real `E:` restore test.

