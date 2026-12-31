# Implementation Plan: P0 Security Hotfix

**Document:** `docs/plans/p0-security-hotfix.md`  
**Author:** Principal Engineer  
**Date:** 2026-11-07  
**Scope:** Targeted closure of critical security defects from `docs/TRUTH_MATRIX.md` (P0 Network exposure, token authentication, path traversal, hardcoded secrets, admin-check gating, and cross-platform portability).

---

## 1. Problem Statement & Objectives
The gap analysis identified high-severity vulnerabilities:
1. Unrestricted network exposure (`0.0.0.0` binding).
2. Unauthenticated privileged REST & WebSocket endpoints allowing arbitrary remote I/O and scan initiation.
3. Hostile path traversal and arbitrary local execution in `/api/artifacts/{id}/restore` and `/system/open_folder`.
4. Hardcoded cryptographic keys (`HMAC_KEY`, `AEGIS-ADMIN-RELEASE`, unencrypted Ed25519 PEM files).
5. Unrestricted bypass of the Windows Administrator requirement via simple config key.
6. Unguarded `os.getuid()` causing crashes on Windows.

Objectives: Apply small, isolated, surgical fixes backed by regression tests failing before and passing after.

---

## 2. Planned Changes by Workstream

### Workstream 1: Network Exposure & Host/Origin Protection
- **Target Files:**
  - `run_backend_admin.bat`, `run_production.bat`, `run_servers.py`, `src/service/server.py`, `src/core/config.py`.
- **Logic:**
  - Replace `--host 0.0.0.0` with `--host 127.0.0.1` across all batch files and default server configuration.
  - In `src/service/server.py`, validate server bind settings: if host != loopback (`127.0.0.1`, `localhost`, `::1`), require `CONFIG["allow_remote_binding"] == True` AND an active auth token configured. If either condition fails, refuse startup with a descriptive error.
  - Implement Host header and Origin header middleware checking against an allowlist (`127.0.0.1`, `localhost`, `::1`) with matching port; reject mismatches with HTTP 400/403 to prevent DNS rebinding. Set CORS origins strictly to loopback allowlist.

### Workstream 2: Minimum Viable Authentication (Token Guard)
- **Target Files:**
  - `src/security/auth.py` (new/updated token storage & generation).
  - `src/service/server.py` (FastAPI authentication dependency / middleware).
  - `aegis_forensic_desktop/lib/services/api_service.dart`, `websocket_service.dart`.
  - `src/cli/main.py`.
- **Logic:**
  - On backend startup, generate a 256-bit cryptographic token (`secrets.token_urlsafe(32)`).
  - Store token in a per-user protected file (`~/.aegisrecover/auth_token`):
    - Windows: Set file DACL restricting access strictly to the current user (via `win32security` or `icacls`).
    - Unix/Linux: Set file permissions to `0600`.
  - Require `Authorization: Bearer <token>` on all `/api/*`, `/device/*`, `/system/*` routes, except `/api/health`.
  - Verify tokens using `secrets.compare_digest` in constant time; return HTTP 401 with plain text message: `Unauthorized: Missing or invalid authentication token`.
  - For WebSockets (`/ws/{client_id}` and `/ws/jobs/{job_id}`): Require authentication via first-message handshake or `Sec-WebSocket-Protocol` subprotocol. Reject unauthenticated WebSocket connections.
  - Update Flutter `api_service.dart` and `websocket_service.dart` to read `~/.aegisrecover/auth_token` and supply `Authorization` headers.

### Workstream 3: Path Traversal & Safe File Execution
- **Target Files:**
  - `src/util/security.py` (or `src/core/security_utils.py`):
    - Implement `sanitize_filename(filename: str, fallback_ext: str = "bin") -> str`:
      - Remove directory components (`os.path.basename`).
      - Strip null bytes (`\x00`), control characters ($< 32$).
      - Remove alternate data streams (`:`).
      - Strip trailing dots, spaces, and path separators.
      - Check against Windows reserved device names (`CON`, `PRN`, `AUX`, `NUL`, `COM1-9`, `LPT1-9`).
      - Enforce 255 character limit.
      - Fallback to safe random identifier if empty or invalid.
    - Implement `resolve_within(base_dir: str | Path, candidate: str | Path) -> Path`:
      - Fully resolve absolute path (resolving symlinks and junctions).
      - Verify resolved path starts within resolved `base_dir`.
      - Prohibit destination resolving to source drive path.
  - `src/service/server.py`:
    - Update `POST /api/artifacts/{id}/restore` to use `sanitize_filename()` and `resolve_within()`.
    - Update `POST /system/open_folder`: Validate target exists, is strictly a directory (`os.path.isdir`), and is resolved within `CONFIG["restored_dir"]` or `CONFIG["reports_dir"]`. Reject files, UNC paths, and unapproved locations.

### Workstream 4: Hardcoded Secrets & Key Protection
- **Target Files:**
  - `src/security/audit.py`:
    - Remove literal `HMAC_KEY = b"AEGIS_TAMPER_RESISTANT_AUDIT_KEY_2025"`.
    - On first initialization, generate a random 32-byte HMAC key.
    - On Windows, encrypt key using DPAPI (`win32crypt.CryptProtectData`). On POSIX, use 0600 file in user directory.
    - Backward compatibility: If an audit log entry cannot be validated with the current key, attempt verification with legacy key only if marked `"key_version": "legacy_v1"`.
  - `src/service/server.py`:
    - In `POST /system/lockdown` (action `RELEASE`), remove `"AEGIS-ADMIN-RELEASE"`. Require active Bearer auth + explicit request parameter `confirmation: "CONFIRM_RELEASE"`.
  - `src/security/manifest_signer.py`:
    - Replace `serialization.NoEncryption()` with DPAPI-backed protection or encrypted PKCS#8 key with user-scoped restricted ACL.

### Workstream 5: Admin-Check Bypass Guard
- **Target Files:**
  - `src/service/server.py`:
    - In `admin_check_middleware`: Only allow `CONFIG.get("ignore_admin_check")` if `os.environ.get("AEGIS_TEST_MODE") == "1"`.
    - In production (when `AEGIS_TEST_MODE` is unset or != "1"), ignore the config flag and always enforce `IsUserAnAdmin()`. Log prominent warning if bypass is engaged.

### Workstream 6: Cross-Platform Portability (`os.getuid()`)
- **Target Files:**
  - `src/service/server.py`:
    - Replace `os.getuid()` around line 3013 with a safe helper: `os.getuid() if hasattr(os, "getuid") else os.getlogin()`.

---

## 3. Test Strategy & Verification
1. `tests/unit/test_security_network.py`:
   - Assert default binding is loopback.
   - Assert non-loopback without token is rejected.
   - Assert Host/Origin header validation blocks rebinding.
2. `tests/unit/test_security_auth.py`:
   - Programmatically enumerate all FastAPI endpoints from `app.routes`.
   - Assert all endpoints except `/api/health` return HTTP 401 without Bearer token.
   - Assert all endpoints succeed with valid token.
   - Assert timing-safe comparison and secure token ACL.
3. `tests/unit/test_security_path.py`:
   - Test `sanitize_filename` and `resolve_within` against malicious corpus (`../../`, `..\..\`, `CON`, `NUL`, `a:b`, `x\x00.exe`, UNC paths).
   - Test `POST /system/open_folder` rejects files and unapproved directories.
4. `tests/unit/test_security_secrets.py`:
   - Scan `src/` AST / regex for hardcoded secrets.
   - Assert DPAPI/protected storage of audit keys and Ed25519 keys.
   - Verify audit log tampering detection and key isolation.
5. Re-run `tests/unit`, `tests/integration`, and `tests/test_full_pipeline.py` (with token).
6. Run `flutter analyze` and `flutter build windows --debug`.

---

## 4. Deliverables
- `docs/SECURITY_NOTES.md`
- Updates to `docs/ISSUES.md` (closing resolved items)
- `CHANGELOG.md` entry

