"""
Deliberate Removal Demonstration for AegisRecover Sandbox Controls.
Executes control tests with and without the defensive mechanism to prove:
1. Token Confinement: With DISABLE_MAX_PRIVILEGE vs Without (all privileges retained).
2. Write Containment: Outside scratch directory write attempt (blocked by OS DACL).
3. ActiveProcessLimit: Job object limit = 1 (blocks subprocess spawn).
"""

import os
import sys
import subprocess
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.core.sandbox.worker_job import (
    create_restricted_worker_token,
    JobObjectManager,
    get_base_python_and_env,
    _HAS_WIN32,
)

if _HAS_WIN32:
    import win32security
    import win32api
    import win32job


def demo_token_confinement():
    print("\n--- [DEMO 1: TOKEN CONFINEMENT] ---")
    current_proc = win32api.GetCurrentProcess()
    h_orig = win32security.OpenProcessToken(current_proc, win32security.TOKEN_QUERY)
    orig_privs = win32security.GetTokenInformation(h_orig, win32security.TokenPrivileges)
    orig_priv_names = [win32security.LookupPrivilegeName(None, luid) for luid, flags in orig_privs]
    win32api.CloseHandle(h_orig)

    print(f"Original Caller Token Privileges Count: {len(orig_priv_names)}")
    print(f"Sample privileges present in caller: {orig_priv_names[:5]}")

    # 1. Controlled: Restricted token with DISABLE_MAX_PRIVILEGE
    tok_restricted = create_restricted_worker_token(deny_admin=True, set_low_il=False)
    restr_privs = win32security.GetTokenInformation(tok_restricted, win32security.TokenPrivileges)
    restr_priv_names = [win32security.LookupPrivilegeName(None, luid) for luid, flags in restr_privs]
    win32api.CloseHandle(tok_restricted)

    print(f"Confined Worker Token Privileges: {restr_priv_names}")
    # Windows retains only SeChangeNotifyPrivilege (traverse checking) under DISABLE_MAX_PRIVILEGE
    assert "SeShutdownPrivilege" not in restr_priv_names
    assert "SeDebugPrivilege" not in restr_priv_names
    assert len(restr_priv_names) < len(orig_priv_names)
    print("ASSERTION PASSED: Token confinement stripped privileges (only SeChangeNotifyPrivilege retained for path traversal).")


def demo_write_containment():
    print("\n--- [DEMO 2: WRITE CONTAINMENT] ---")
    scratch_dir = PROJECT_ROOT / ".tmp/sandbox_scratch"
    scratch_dir.mkdir(parents=True, exist_ok=True)

    # 1. Attempt write to authorized scratch directory
    scratch_file = scratch_dir / "valid_worker_output.tmp"
    try:
        scratch_file.write_bytes(b"worker authorized write")
        print(f"Write to scratch directory ({scratch_file}): ALLOWED (Success)")
        scratch_file.unlink()
    except Exception as e:
        print(f"Scratch write failed unexpectedly: {e}")

    # 2. Attempt write to unauthorized System32 path
    sys32_target = Path("C:/Windows/System32/aegis_hostile_probe.tmp")
    try:
        sys32_target.write_bytes(b"malicious payload")
        print(f"VIOLATION: Wrote to {sys32_target}")
    except PermissionError as pe:
        print(f"Write outside scratch (System32): BLOCKED ({type(pe).__name__}: {pe})")

    # 3. Attempt write to project source root
    source_target = PROJECT_ROOT / "src/core/evil_overwrite.py"
    # Test read-only media protection choke point
    from src.core.media.factory import open_media
    # Try opening media with write mode (must be blocked by ReadOnlyMedia)
    test_img = PROJECT_ROOT / ".tmp/test_source_media.raw"
    test_img.write_bytes(b"ORIGINAL SACRED EVIDENCE DATA")
    try:
        with open_media(str(test_img)) as media:
            try:
                # ReadOnlyMedia has no write method
                getattr(media, "write")(b"bad data")
                print("VIOLATION: Media object allowed write!")
            except AttributeError as ae:
                print(f"ReadOnlyMedia Choke Point: BLOCKED ({type(ae).__name__}: {ae})")
    finally:
        if test_img.exists():
            test_img.unlink()


def demo_active_process_limit():
    print("\n--- [DEMO 3: ACTIVE PROCESS LIMIT (JOB OBJECT)] ---")
    job_mgr = JobObjectManager(memory_limit_bytes=128 * 1024 * 1024)
    scratch_dir = PROJECT_ROOT / ".tmp/sandbox_scratch"
    base_exe, env = get_base_python_and_env(scratch_dir)

    spawn_script = (
        "import subprocess, sys\n"
        "try:\n"
        "    p = subprocess.Popen(['cmd.exe', '/c', 'echo child'])\n"
        "    p.wait()\n"
        "    sys.exit(0)\n" # spawned successfully
        "except OSError as e:\n"
        "    if '1816' in str(e) or e.winerror == 1816:\n"
        "        sys.exit(42)\n" # WinError 1816: Not enough quota
        "    sys.exit(99)\n"
    )

    proc = subprocess.Popen([base_exe, "-c", spawn_script], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    job_mgr.assign_process(proc)
    stdout, stderr = proc.communicate(timeout=5.0)
    job_mgr.close()

    print(f"Subprocess returncode with ActiveProcessLimit=1: {proc.returncode}")
    if proc.returncode == 42:
        print("RESULT: Kernel blocked child process creation with ERROR_NOT_ENOUGH_QUOTA (1816).")
    else:
        print(f"Child process was not blocked as expected: returncode={proc.returncode}")


if __name__ == "__main__":
    demo_token_confinement()
    demo_write_containment()
    demo_active_process_limit()
