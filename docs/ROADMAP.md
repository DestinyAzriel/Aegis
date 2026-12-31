# AegisRecover Engineering Roadmap (v2.1 $\rightarrow$ v2.2)

**Status:** Approved for Implementation  
**Standard:** NIST SP 800-86 / ISO/IEC 27037 Forensic Readiness  
**Target Architecture:** Dual-Audience (Simple Mode + Forensic Expert Mode)

---

## Strategic Phases & Priorities

```mermaid
flowchart TD
    Phase1["Phase 1: Forensic Safety & ReadOnlyMedia Choke Point"] --> Phase2["Phase 2: API Security & Vulnerability Remediation"]
    Phase2 --> Phase3["Phase 3: Deep Carving Engine & Repairer Hardening"]
    Phase3 --> Phase4["Phase 4: Checkpoint, Resume & Job State Machine"]
    Phase4 --> Phase5["Phase 5: Typing, Frontend Verification & Test Suite"]
    Phase5 --> Phase6["Phase 6: Verifiable ML Classifier & Reassembly"]
```

---

### Phase 1: Forensic Safety & `ReadOnlyMedia` Choke Point (Urgency: Critical)
*Goal: Guarantee zero write-access to source media across every code path and eliminate resource leaks.*

1. **`ReadOnlyMedia` Abstraction (`src/core/media.py`):**
   - Provide a unified context manager wrapping physical drive handles and disk image files.
   - Enforce `GENERIC_READ` and `FILE_SHARE_READ | FILE_SHARE_WRITE`. Explicitly reject any write flags (`w`, `r+`, `a`, `GENERIC_WRITE`).
   - Enforce sector boundary alignment (512-byte and 4096-byte) on read offsets and lengths.
2. **Codebase Migration:**
   - Migrate `src/core/scanner.py`, `src/core/reader.py`, `src/core/partition.py`, and `src/service/server.py` to route exclusively through `ReadOnlyMedia`.
3. **Handle Leak Resolution (`ISSUE-004`):**
   - Guarantee that closing `ReadOnlyMedia` closes underlying Win32 handles and file descriptors immediately, resolving `WinError 32` teardown failures.
4. **Verification & Testing:**
   - Write `tests/unit/test_readonly_media.py` asserting write rejection, 4096-byte sector reading, and clean disposal.

---

### Phase 2: API Security & Vulnerability Hardening (Urgency: Critical)
*Goal: Protect the host system against unauthenticated network control, path traversal, and arbitrary execution.*

1. **Path Traversal Remediation (`ISSUE-014`):**
   - Sanitize `original_filename` in `restore_artifact` using `os.path.basename` and enforce resolved canonical destination containment.
2. **Arbitrary File Launch Remediation (`ISSUE-014`):**
   - Restrict `POST /system/open_folder` to explicitly verified subdirectories inside `CONFIG["restored_dir"]` or `CONFIG["reports_dir"]`. Reject arbitrary file paths.
3. **Authentication Layer (`ISSUE-013`):**
   - Introduce token-based session authentication (`HTTPBearer` or local loopback token) on all endpoints.
4. **Key Storage Protection (`ISSUE-012`):**
   - Migrate HMAC secrets and Ed25519 private keys from plain text to encrypted storage (Windows DPAPI or password-protected PKCS#8).

---

### Phase 3: Deep Carving Engine & Precision Refinement (Urgency: High)
*Goal: Eliminate false positive triggers and provide genuine structural validation.*

1. **Secondary Validation on Short Signatures (`ISSUE-010`):**
   - Add structural header validation for `ICO` (reserved zero word, image type 1, entry count $\ge$ 1) and `TTF` (offset table check, numTables sanity) to eliminate 53.8% false positive rate.
2. **Container Format Parsing:**
   - Implement atom header size parsing for MP4/MOV/AVI rather than generic streaming fallback.
3. **Genuine File Repairers (`ISSUE-011`):**
   - Upgrade JPEG, PNG, PDF, ZIP, and SQLite repairers from simple magic-byte wrappers to structural reconstructors.
   - Implement `tests/unit/test_repairers.py` with real corrupted file samples.

---

### Phase 4: Checkpoint, Resume & Job State Machine (Urgency: Medium)
*Goal: Support resilient multi-terabyte drive recoveries that survive reboots or interruptions.*

1. **Persistent Checkpointing (`ISSUE-015`):**
   - Create `scan_checkpoints` table in `sessions.db`.
   - Persist scanned LBA offset every 10,000 sectors or 5 seconds.
2. **Resume Endpoint:**
   - Implement `POST /api/jobs/{job_id}/resume` continuing I/O from the last recorded LBA checkpoint.
3. **Strict Finite State Machine:**
   - Enforce explicit state transitions (`QUEUED` $\rightarrow$ `RUNNING` $\leftrightarrow$ `PAUSED` $\rightarrow$ `COMPLETED` / `FAILED` / `CANCELED`).

---

### Phase 5: Code Quality, Typing, and Frontend Verification (Urgency: Medium)
*Goal: Eliminate technical debt and achieve strict type compliance and clean analysis.*

1. **Mypy Static Typing Remediation (`ISSUE-008`):**
   - Resolve 91 non-strict errors and achieve clean baseline across `src/core/`, `src/security/`, and `src/service/`.
   - Deduplicate endpoint definitions in `src/service/server.py`.
   - Remove Linux-only `os.getuid()` calls in favor of cross-platform helpers.
2. **Frontend Analysis & Test Coverage (`ISSUE-006`, `ISSUE-007`):**
   - Fix 147 Dart analysis issues (unused imports, dead code, deprecated `.withOpacity`).
   - Implement widget and provider tests in `aegis_forensic_desktop/test/`.

---

### Phase 6: Verifiable ML Classifier & Reassembly (Urgency: Low/Research)
*Goal: Provide empirical, reproducible machine learning capabilities.*

1. **Model Training & Integration (`ISSUE-009`):**
   - Train an ONNX fragment classifier on synthetic and open-domain datasets.
   - Benchmark on held-out test data and document precision/recall.
2. **Model Integrity & Provenance:**
   - Store model checksums in session manifests; publish evaluation notebooks and training artifacts.

