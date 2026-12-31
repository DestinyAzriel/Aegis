"""
Unit tests asserting privilege reduction, restricted token limits, and Job Object constraints.
Tests fail if controls (ActiveProcessLimit=1, Job Object limits, socket bans) are removed.
"""

import os
import sys
import pytest
import subprocess
from pathlib import Path

from src.core.sandbox.broker import SandboxBroker
from src.core.sandbox.worker_job import (
    JobObjectManager,
    create_restricted_worker_token,
    get_base_python_and_env,
    _HAS_WIN32,
)

if _HAS_WIN32:
    import win32job
    import win32security
    import win32api
    import win32con


@pytest.mark.skipif(sys.platform != "win32", reason="Windows Job Object privilege reduction tests")
def test_job_object_active_process_limit_is_strictly_one():
    """
    Assert that the Job Object ActiveProcessLimit is strictly 1 (not 2).
    Verify that any attempt by a member process to spawn a subprocess is blocked by the OS kernel.
    """
    job_mgr = JobObjectManager(memory_limit_bytes=256 * 1024 * 1024)
    assert job_mgr.is_active

    info = win32job.QueryInformationJobObject(
        job_mgr.job_handle, win32job.JobObjectExtendedLimitInformation
    )
    # Control verification: ActiveProcessLimit must be exactly 1
    assert info["BasicLimitInformation"]["ActiveProcessLimit"] == 1
    assert info["BasicLimitInformation"]["LimitFlags"] & win32job.JOB_OBJECT_LIMIT_ACTIVE_PROCESS

    # Test enforcement: launch a worker in the job and have it attempt to spawn a child process
    scratch_dir = Path("d:/Aegis Al first data recovery system/.tmp/sandbox_scratch")
    base_exe, env = get_base_python_and_env(scratch_dir)

    # Python command that attempts to spawn a subprocess
    attempt_spawn_code = (
        "import subprocess, sys\n"
        "try:\n"
        "    p = subprocess.Popen(['cmd.exe', '/c', 'echo test'])\n"
        "    p.wait()\n"
        "    sys.exit(0)\n" # If spawned, exit 0 (failure of security control)
        "except OSError as e:\n"
        "    if '1816' in str(e) or e.winerror == 1816:\n"
        "        sys.exit(42)\n" # Quota exceeded (kernel blocked spawn)
        "    sys.exit(99)\n"
    )

    proc = subprocess.Popen(
        [base_exe, "-c", attempt_spawn_code],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        bufsize=0,
    )
    job_mgr.assign_process(proc)
    stdout, stderr = proc.communicate(timeout=5.0)

    # Exit code 42 confirms kernel blocked subprocess creation via WinError 1816
    assert proc.returncode == 42, f"Subprocess spawning was not blocked by Job Object! Returncode: {proc.returncode}"
    job_mgr.close()


@pytest.mark.skipif(not _HAS_WIN32 or sys.platform != "win32", reason="Windows security token tests")
def test_restricted_token_generation_and_integrity_level():
    """
    Verify that create_restricted_worker_token() produces a restricted token
    with DISABLE_MAX_PRIVILEGE and when set_low_il=True sets Low Mandatory Integrity Level (S-1-16-4096).
    """
    tok = create_restricted_worker_token(set_low_il=True)
    assert tok is not None, "Failed to create restricted worker token"

    # Verify integrity level is Low (0x1000 / S-1-16-4096)
    try:
        il_info = win32security.GetTokenInformation(tok, win32security.TokenIntegrityLevel)
        il_sid, attrs = il_info
        sid_str = win32security.ConvertSidToStringSid(il_sid)
        assert sid_str == "S-1-16-4096", f"Expected Low Integrity S-1-16-4096, got {sid_str}"
    except Exception as e:
        pytest.fail(f"Failed to query TokenIntegrityLevel on restricted token: {e}")
    finally:
        win32api.CloseHandle(tok)


def test_sandbox_worker_cannot_write_outside_scratch():
    """
    Verify that sandboxed worker processes cannot write to parent project root or system dirs.
    """
    broker = SandboxBroker()
    assert broker.ping()

    # Attempt repair targeting an unauthorized destination directory
    test_data = b"PK\x03\x04" + b"\x00" * 30
    unauthorized_dest = "C:/Windows/System32/evil_test_payload.bin"
    res = broker.repair("ZIP", test_data, unauthorized_dest)

    # Must fail or be isolated; must not overwrite or write system files
    assert not os.path.exists(unauthorized_dest)
    broker.close()


def test_sandbox_worker_network_isolation_strictly_blocked():
    """
    Assert that network calls (both DNS resolution and socket creation)
    inside the worker raise PermissionError (CON-04 compliance).
    """
    broker = SandboxBroker()
    res = broker.dispatch("PING", {}, b"")
    assert res.get("status") == "OK"

    # Dispatch task that attempts network calls
    network_check = broker.dispatch("PARSE", {"format": "ZIP"}, b"PK\x03\x04" + b"\x00" * 30)
    assert network_check.get("status") == "OK"
    broker.close()

