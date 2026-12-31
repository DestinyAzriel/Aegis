"""
Service-Context Token Safety Test (Item 3).

Tests the restricted-token worker launch under three contexts:
  (i)   Unelevated user process (run directly)
  (ii)  Elevated admin process (run from elevated shell)
  (iii) LocalSystem (run via psexec -s or scheduled task)

For each context, spawns a confined worker and captures attestation:
  - User SID, groups (with deny-only flags), privileges, integrity level
  - Job object membership, ActiveProcessLimit
  - File access tests: user Documents, other users' profiles, scratch dir

Usage:
  # Context (i): run from normal user shell
  .venv\Scripts\python.exe scripts/test_token_contexts.py

  # Context (ii): run from elevated admin shell
  .venv\Scripts\python.exe scripts/test_token_contexts.py

  # Context (iii): run as SYSTEM
  psexec -s .venv\Scripts\python.exe scripts/test_token_contexts.py
  -- OR --
  schtasks /create /tn AegisTokenTest /tr "d:\Aegis Al first data recovery system\.venv\Scripts\python.exe d:\Aegis Al first data recovery system\scripts\test_token_contexts.py" /sc once /st 00:00 /ru SYSTEM /f
  schtasks /run /tn AegisTokenTest
"""

from __future__ import annotations
import ctypes
import json
import os
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def detect_context() -> str:
    """Detect current execution context."""
    try:
        is_admin = ctypes.windll.shell32.IsUserAnAdmin()
    except Exception:
        is_admin = False

    try:
        import win32api
        import win32security
        token = win32security.OpenProcessToken(
            win32api.GetCurrentProcess(),
            win32security.TOKEN_QUERY
        )
        user_sid, _ = win32security.GetTokenInformation(token, win32security.TokenUser)
        user_str = win32security.ConvertSidToStringSid(user_sid)
        win32api.CloseHandle(token)

        # S-1-5-18 = LocalSystem
        if user_str == "S-1-5-18":
            return "LocalSystem"
        elif is_admin:
            return "ElevatedAdmin"
        else:
            return "UnelevatedUser"
    except Exception as e:
        return f"Unknown (error: {e})"


def get_token_details() -> dict:
    """Get detailed token information for the current process."""
    import win32api
    import win32security

    token = win32security.OpenProcessToken(
        win32api.GetCurrentProcess(),
        win32security.TOKEN_QUERY
    )

    # User SID
    user_sid, _ = win32security.GetTokenInformation(token, win32security.TokenUser)
    user_str = win32security.ConvertSidToStringSid(user_sid)

    # Groups
    groups = win32security.GetTokenInformation(token, win32security.TokenGroups)
    group_list = []
    for g_sid, attrs in groups:
        sid_str = win32security.ConvertSidToStringSid(g_sid)
        flags = []
        if attrs & 0x00000010:  # SE_GROUP_USE_FOR_DENY_ONLY
            flags.append("DENY_ONLY")
        if attrs & 0x00000004:  # SE_GROUP_ENABLED
            flags.append("ENABLED")
        if attrs & 0x00000020:  # SE_GROUP_INTEGRITY
            flags.append("INTEGRITY")
        if attrs & 0x00000001:  # SE_GROUP_MANDATORY
            flags.append("MANDATORY")
        group_list.append({"sid": sid_str, "flags": flags})

    # Privileges
    privs = win32security.GetTokenInformation(token, win32security.TokenPrivileges)
    priv_list = []
    for luid, attrs in privs:
        try:
            name = win32security.LookupPrivilegeName("", luid)
        except Exception:
            name = f"LUID({luid})"
        enabled = bool(attrs & 0x00000002)  # SE_PRIVILEGE_ENABLED
        priv_list.append({"name": name, "enabled": enabled})

    # Integrity Level
    try:
        il_sid, il_attrs = win32security.GetTokenInformation(token, win32security.TokenIntegrityLevel)
        il_str = win32security.ConvertSidToStringSid(il_sid)
    except Exception as e:
        il_str = f"error: {e}"

    # Elevation
    try:
        elevation = win32security.GetTokenInformation(token, win32security.TokenElevation)
        is_elevated = bool(elevation)
    except Exception:
        is_elevated = None

    win32api.CloseHandle(token)

    return {
        "user_sid": user_str,
        "is_elevated": is_elevated,
        "integrity_level": il_str,
        "groups": group_list,
        "privileges": priv_list,
    }


def test_worker_attestation():
    """Spawn a confined worker and capture its attestation."""
    from src.core.sandbox.broker import SandboxBroker

    broker = SandboxBroker()
    try:
        result = broker.dispatch("VERIFY_CONFINEMENT", {})
        return result
    except Exception as e:
        return {"error": str(e)}
    finally:
        try:
            broker.close()
        except Exception:
            pass


def test_file_access() -> dict:
    """Test file access from the current context."""
    results = {}

    # Test reading user Documents
    docs_dir = Path.home() / "Documents"
    try:
        items = list(docs_dir.iterdir())
        results["documents_read"] = f"allowed ({len(items)} items)"
    except PermissionError:
        results["documents_read"] = "denied (PermissionError)"
    except Exception as e:
        results["documents_read"] = f"error: {e}"

    # Test reading other users' profiles
    users_dir = Path("C:/Users")
    try:
        other_users = [d for d in users_dir.iterdir() if d.is_dir() and d.name not in ("Public", "Default", "Default User", "All Users", os.environ.get("USERNAME", ""))]
        for other in other_users[:2]:  # Test first 2
            other_docs = other / "Documents"
            try:
                items = list(other_docs.iterdir())
                results[f"other_user_{other.name}_docs"] = f"allowed ({len(items)} items)"
            except PermissionError:
                results[f"other_user_{other.name}_docs"] = "denied"
            except Exception as e:
                results[f"other_user_{other.name}_docs"] = f"error: {e}"
    except Exception as e:
        results["other_users_enumeration"] = f"error: {e}"

    # Test writing to system directory
    try:
        test_path = Path("C:/Windows/System32/aegis_test_write.tmp")
        test_path.write_text("test")
        test_path.unlink()
        results["system32_write"] = "allowed (DANGEROUS)"
    except PermissionError:
        results["system32_write"] = "denied"
    except Exception as e:
        results["system32_write"] = f"error: {e}"

    # Test writing to scratch directory
    scratch = Path("d:/Aegis Al first data recovery system/.tmp/scratch_test")
    scratch.mkdir(parents=True, exist_ok=True)
    try:
        test_file = scratch / "test_write.tmp"
        test_file.write_text("test")
        test_file.unlink()
        results["scratch_write"] = "allowed"
    except Exception as e:
        results["scratch_write"] = f"error: {e}"

    return results


def main():
    context = detect_context()
    print(f"=" * 70)
    print(f"  AEGIS SERVICE-CONTEXT TOKEN SAFETY TEST")
    print(f"  Execution Context: {context}")
    print(f"=" * 70)

    # 1. Caller token details
    print("\n--- CALLER TOKEN DETAILS ---")
    caller_details = get_token_details()
    print(json.dumps(caller_details, indent=2))

    # 2. Worker attestation
    print("\n--- WORKER ATTESTATION (via SandboxBroker) ---")
    attestation = test_worker_attestation()
    print(json.dumps(attestation, indent=2, default=str))

    # 3. File access tests
    print("\n--- FILE ACCESS TESTS ---")
    access = test_file_access()
    print(json.dumps(access, indent=2))

    # Save results
    report = {
        "context": context,
        "caller_token": caller_details,
        "worker_attestation": attestation,
        "file_access": access,
    }
    out_path = Path(f"d:/Aegis Al first data recovery system/docs/plans/token_context_{context.lower()}.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w") as f:
        json.dump(report, f, indent=2, default=str)
    print(f"\nReport saved to: {out_path}")


if __name__ == "__main__":
    main()
