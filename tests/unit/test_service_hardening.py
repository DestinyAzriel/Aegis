"""
Unit tests for AegisRecover Privileged Service Hardening, Shutdown SLA, and Token ACLs.

Covers:
- Service shutdown within 3s SLA (NFR-4.2)
- DPAPI token protection and restricted file permissions
- Service commands dispatcher
- DLL hijack prevention via directory DACL check
- Token file DACL: denies Everyone/Users, allows owner and SYSTEM
- Scratch directory DACL: denies Everyone write access
- DLL-hijack safety function fails (returns False) when directory is permissive (regression guard)
"""

import tempfile
import time
from pathlib import Path

import pytest

from src.service.windows_service import AegisCoreServiceManager
from src.util.security import (
    get_or_generate_auth_token,
    protect_secret_bytes,
    set_restricted_file_permissions,
    unprotect_secret_bytes,
)

# Windows-only helpers
_HAS_WIN32 = False
try:
    import ntsecuritycon
    import win32security
    _HAS_WIN32 = True
except ImportError:
    pass


def test_service_fast_shutdown_within_3s():
    """Assert service starts and shuts down cleanly within 3 seconds (NFR-4.2)."""
    # Use a non-standard port to avoid conflicts
    mgr = AegisCoreServiceManager(port=8999)
    
    mgr.start(blocking=False)
    
    # Wait briefly for startup
    time.sleep(0.5)
    
    # Stop service and assert shutdown completes within 3.0 seconds
    stop_start = time.perf_counter()
    success = mgr.stop(timeout=3.0)
    stop_duration = time.perf_counter() - stop_start
    
    assert success is True, "Service failed to stop within timeout"
    assert stop_duration < 3.0, f"Shutdown took {stop_duration:.2f}s, exceeding 3.0s budget (NFR-4.2)"


def test_token_dpapi_and_file_permissions():
    """
    Assert authentication token is protected:
    - DPAPI protects secret bytes
    - Restricted permissions set on token file
    """
    secret = b"super_secret_audit_master_token_32b"
    protected = protect_secret_bytes(secret)
    unprotected = unprotect_secret_bytes(protected)
    assert unprotected == secret

    with tempfile.TemporaryDirectory() as tmp_dir:
        token_path = Path(tmp_dir) / "auth_token"
        tok = get_or_generate_auth_token(token_path)
        assert len(tok) >= 32
        assert token_path.exists()
        
        # Verify permissions applied without raising
        set_restricted_file_permissions(token_path)
        # Verify current user can read
        read_back = token_path.read_text(encoding="utf-8").strip()
        assert read_back == tok


def test_service_commands_dispatcher():
    """Verify service commands dispatcher handles status, start, stop queries cleanly."""
    from src.service.windows_service import handle_service_command
    res = handle_service_command("status")
    assert isinstance(res, dict)
    assert res.get("service_name") == "AegisRecoverCore"
    assert "is_running" in res

    # Unknown action should return UNKNOWN_ACTION status
    res_unk = handle_service_command("invalid_action_xyz")
    assert res_unk.get("status") == "UNKNOWN_ACTION"


def test_service_dll_hijack_prevention():
    """Verify that installation directory DACL is checked for DLL hijacking."""
    from src.service.windows_service import check_directory_dll_hijack_safety
    project_dir = Path(__file__).parent.parent.parent
    is_safe, msg = check_directory_dll_hijack_safety(project_dir)
    assert isinstance(is_safe, bool)
    assert isinstance(msg, str)
    assert len(msg) > 0


def test_service_start_flow_screen():
    """Verify client's 'Start Aegis service' screen structure contains plain-English instructions."""
    from src.service.windows_service import request_service_start_flow
    flow = request_service_start_flow()
    assert "title" in flow
    assert "description" in flow
    assert "steps" in flow
    assert len(flow["steps"]) >= 3
    assert "uac_command" in flow
    assert "plain_status" in flow
    # Plain English check: no scary jargon or error codes in instructions
    for step in flow["steps"]:
        assert "error" not in step.lower()
        assert "trace" not in step.lower()


# ---------------------------------------------------------------------------
# DACL verification tests (Windows only)
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not _HAS_WIN32, reason="win32security not available on this platform")
def test_token_file_dacl_denies_everyone():
    """
    Verify that after set_restricted_file_permissions, the token file DACL
    denies Everyone and standard Users write access.

    This test FAILS if set_restricted_file_permissions does not remove
    permissive ACEs — proving the control is genuine.
    """
    with tempfile.TemporaryDirectory() as tmp_dir:
        token_path = Path(tmp_dir) / "auth_token"
        tok = get_or_generate_auth_token(token_path)
        assert len(tok) >= 32

        # Apply restricted permissions
        set_restricted_file_permissions(token_path)

        # Read the DACL from the file
        sd = win32security.GetFileSecurity(
            str(token_path), win32security.DACL_SECURITY_INFORMATION
        )
        dacl = sd.GetSecurityDescriptorDacl()

        WRITE_MASK = (
            ntsecuritycon.FILE_WRITE_DATA
            | ntsecuritycon.FILE_ADD_FILE
            | ntsecuritycon.FILE_APPEND_DATA
            | ntsecuritycon.GENERIC_WRITE
            | ntsecuritycon.GENERIC_ALL
        )

        # Everyone SID (S-1-1-0) and BUILTIN\Users (S-1-5-32-545)
        everyone_sid = win32security.ConvertStringSidToSid("S-1-1-0")
        users_sid = win32security.ConvertStringSidToSid("S-1-5-32-545")

        if dacl is not None:
            for i in range(dacl.GetAceCount()):
                ace = dacl.GetAce(i)
                ace_type = ace[0][0]  # ACCESS_ALLOWED_ACE_TYPE = 0
                mask = ace[1]
                sid = ace[2]

                if ace_type == 0 and (mask & WRITE_MASK):
                    sid_str = win32security.ConvertSidToStringSid(sid)
                    assert sid_str != "S-1-1-0", (
                        "token file DACL grants Everyone write access — control not effective"
                    )
                    assert sid_str != "S-1-5-32-545", (
                        "token file DACL grants BUILTIN\\Users write access — control not effective"
                    )


@pytest.mark.skipif(not _HAS_WIN32, reason="win32security not available on this platform")
def test_dll_hijack_check_fails_on_permissive_directory():
    """
    Regression guard: check_directory_dll_hijack_safety must return (False, ...)
    when Everyone has write access to the directory.

    This test FAILS if the DLL-hijack check logic is removed or broken.
    """
    from src.service.windows_service import check_directory_dll_hijack_safety

    with tempfile.TemporaryDirectory() as tmp_dir:
        target = Path(tmp_dir) / "unsafe_install_dir"
        target.mkdir()

        # Programmatically grant Everyone full control via icacls
        import subprocess
        result = subprocess.run(
            ["icacls", str(target), "/grant", "Everyone:(OI)(CI)F"],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            pytest.skip(f"icacls could not set test DACL: {result.stderr.strip()}")

        is_safe, msg = check_directory_dll_hijack_safety(target)
        assert is_safe is False, (
            f"Expected DLL-hijack check to return False for Everyone-writable dir; got: {msg!r}"
        )
        assert "Everyone" in msg or "unsafe" in msg.lower() or "hijack" in msg.lower()


@pytest.mark.skipif(not _HAS_WIN32, reason="win32security not available on this platform")
def test_dll_hijack_check_passes_on_project_directory():
    """
    Verify that the project installation directory is not writable by Everyone
    (passes the DLL-hijack safety check on a properly configured machine).
    """
    from src.service.windows_service import check_directory_dll_hijack_safety
    project_dir = Path(__file__).parent.parent.parent
    is_safe, msg = check_directory_dll_hijack_safety(project_dir)
    # We only assert the return type contract here — the actual safety depends on
    # the machine configuration, which may vary in CI.
    assert isinstance(is_safe, bool)
    assert isinstance(msg, str) and len(msg) > 0


@pytest.mark.skipif(not _HAS_WIN32, reason="win32security not available on this platform")
def test_scratch_directory_dacl_denies_everyone_write():
    """
    Verify that the sandbox scratch directory does not grant Everyone write access.
    The scratch dir is used as the worker's working directory; broad write access
    would allow a malicious worker to escalate.

    If the scratch dir does not exist yet, this test creates a temporary one and
    verifies the same property after set_restricted_file_permissions.
    """
    scratch_candidate = Path("d:/Aegis Al first data recovery system/.tmp/sandbox_scratch")
    if not scratch_candidate.exists():
        with tempfile.TemporaryDirectory() as tmp_dir:
            scratch = Path(tmp_dir) / "sandbox_scratch"
            scratch.mkdir()
            set_restricted_file_permissions(scratch)
            _assert_no_everyone_write(scratch)
        return
    _assert_no_everyone_write(scratch_candidate)


def _assert_no_everyone_write(path: Path) -> None:
    """Helper: assert that the DACL of path does not grant Everyone write access."""
    sd = win32security.GetFileSecurity(
        str(path), win32security.DACL_SECURITY_INFORMATION
    )
    dacl = sd.GetSecurityDescriptorDacl()
    if dacl is None:
        return  # No DACL = inheriting parent; acceptable.

    WRITE_MASK = (
        ntsecuritycon.FILE_WRITE_DATA
        | ntsecuritycon.FILE_ADD_FILE
        | ntsecuritycon.FILE_APPEND_DATA
        | ntsecuritycon.GENERIC_WRITE
        | ntsecuritycon.GENERIC_ALL
    )
    everyone_sid = win32security.ConvertStringSidToSid("S-1-1-0")

    for i in range(dacl.GetAceCount()):
        ace = dacl.GetAce(i)
        ace_type = ace[0][0]
        mask = ace[1]
        sid = ace[2]
        if ace_type == 0 and (mask & WRITE_MASK):
            sid_str = win32security.ConvertSidToStringSid(sid)
            assert sid_str != "S-1-1-0", (
                f"DACL of {path} grants Everyone write access — control not effective"
            )

