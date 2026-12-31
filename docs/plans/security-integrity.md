# Engineering Plan: Security & Integrity Hardening (adversarial reality)

**Date:** 2026-11-13  
**Status:** In Progress  
**Objective:** Harden AegisRecover against untrusted media payloads, local privilege escalation, evidence tampering, and supply-chain vulnerabilities, while enforcing strict offline guarantees and verifiable chain-of-custody.

---

## 1. Principles & Non-Negotiables (AGENTS.md)
1. **Source Media is Sacred:** Under no circumstance shall any service, worker, or tool open source devices/images with write access. Enforced at `ReadOnlyMedia` and audited via AST guards.
2. **Never Claim "Secure" or "Compliant":** Every control states precisely what it mitigates and what remains out of scope. Use "designed to support".
3. **Verifiable Truth Only:** No stubbed, simulated, or hardcoded benchmarks or tests. All reports must derive from measured execution.
4. **Fault Isolation (NFR-4.1):** Malformed, hostile, or bomb-crafted files must crash or time out *only* in untrusted isolated workers. Core service continues scanning.
5. **Full Offline Operation (CON-04):** The entire system operates without outbound network access. Verified by network-isolation tests.

---

## 2. Step Breakdown

### Step 0: Carry-Over Empirical Reporting
- Measure and record independent-decoder agreement table for all formats in the carve corpus.
- Record repair matrix per format × corruption mode including failed modes in `docs/REPAIR_COVERAGE.md`.
- Evaluate classifier: per-class precision/recall/F1, confusion matrix, calibration curve, block-size performance, and analysis of heuristic baseline vs tuned heuristic.
- Measure bifragment carving success rate with and without classifier prior (A/B testing on success rate, not just latency).
- Document `AEGIS_REAL_SAMPLES_DIR` behavior.

### Step 1: Contain Untrusted Parsing (Privileged Broker / Worker Split)
- Create `src/core/sandbox/`:
  - `broker.py`: Privileged core owns device handle, serves read-only byte slices over IPC.
  - `worker.py`: Subprocess spawned under Windows Job Object with memory limits (JobObjectExtendedLimitInformation), restricted token where feasible, CPU-time limits, active process limit 1, kill-on-close, no network access.
  - Parser workers execute untrusted operations: format repair, Pillow thumbnail/image decoding, pypdf parsing, sqlite3 salvage, zip inflation, classifier ONNX inference.
  - `limits.py`: Resource abuse defenses:
    - Zip bomb checks: max compression ratio (e.g. 100:1), total uncompressed size cap (e.g. 500 MB).
    - Image bombs: Pillow `MAX_IMAGE_PIXELS = 89_478_485`, pre-decode dimension sanity checks (width/height <= 16384).
    - PDF caps: max xref depth, max object count (50,000), page limits.
    - SQLite caps: page size limits, max page count validation.
    - Timeouts: hard wall-clock timeout per file parse/repair task (e.g. 5.0 seconds).
  - Malicious fixture corpus: zip bombs, decompression bombs, lying lengths, circular MFT/runlists.
  - Benchmark throughput impact in `docs/BENCHMARKS.md`.

### Step 2: Privilege Split & Service Model
- Service wrapper (`src/service/windows_service.py` / `src/service/service_manager.py`):
  - Windows Service registration using `win32serviceutil` (or graceful fallback CLI daemon if pywin32 service host isn't elevated).
  - CLI commands: `aegisrecover service install | uninstall | start | stop | status`.
  - IPC: Loopback HTTP / Named Pipe with strict ACLs (owner SID + SYSTEM + Administrators only). Token file permissions restricted via DPAPI/ACLs.
  - Clean shutdown within 3 seconds (NFR-4.2) releasing all file and disk handles.

### Step 3: Authorization (RBAC) & API Hardening
- Roles: `examiner` (scan, recover, report), `auditor` (read-only audit, manifests, verify; no device access), `admin` (service config, key management, lockdown release).
- Role-scoped JWT/bearer tokens derived from master session token with revocation and expiration.
- Rate limiting and lockout on repeated auth failures.
- Strict Pydantic models with `extra="forbid"`, type constraints, input length caps.
- Dynamic route inspection test: verify 100% of API endpoints enforce explicit authentication and role checks.
- Production Lockdown flow: Admin role + fresh credential/PIN + one-time nonce; handles closed within 3 seconds; state persisted across restarts.

### Step 4: Audit Log with Independent 3rd-Party Verification
- SHA-256 hash chain with Ed25519-signed checkpoints every N events and at session close.
- Sequence counter, monotonic time, UTC timestamp, actor, role, parent hash.
- Standalone verifier: `tools/aegis_verify.py` (single file, standard library + `cryptography` only, zero Aegis core dependencies).
- Tamper tests: insertion, deletion, reordering, modification, truncation, checkpoint replay.
- `aegisrecover verify-case` CLI command.

### Step 5: Cryptographic Keys, Signed Manifests & Encrypted Vault
- Key lifecycle: DPAPI-protected Ed25519 signing key, Key IDs (SHA-256 fingerprint), public key export, rotation policy, passphrase backup export (Argon2id + AES-256-GCM).
- Signed session manifest: complete case metadata, tool version, build hash, source identity, artifact hashes, audit head hash, repair logs, model hashes, Ed25519 signature.
- Shipped model integrity: model SHA-256 hash signed and verified before ONNX runtime load.
- AES-256-GCM Vault integration: Argon2id KDF, HKDF per-file derivation, 96-bit unique IVs (collision-tested), AAD binding (artifact ID + path + hash).

### Step 6: Supply Chain, Offline Proof & System Hygiene
- Offline guarantee test: mock/intercept all socket connections; assert 0 non-loopback network calls during end-to-end pipeline run.
- SBOM generation (`docs/sbom/cyclonedx-sbom.json`), dependency hash lock checks, `pip-audit` review in `docs/SECURITY_NOTES.md`.
- Sensitive data scrub tests: assert tokens, keys, passwords, and raw evidence never leak into logs or error responses.
- Scratch directory quota and atomic cleanup on exit.

### Step 7: Documentation & Closure
- Final threat model mapping (`docs/THREAT_MODEL.md`).
- Step-by-step auditor guide (`docs/EVIDENCE_VERIFICATION.md`).
- Update `docs/SECURITY_NOTES.md`, `docs/TRUTH_MATRIX.md`, `docs/SRS.md`, `CHANGELOG.md`.
- Comprehensive final report.

---

## 3. Verification & Testing Strategy
- Every component must have deterministic unit and integration tests.
- AST guard (`test_no_direct_media_open.py`) must continue to pass on 100% of source files.
- Full pytest test suite must stay green at every step.

