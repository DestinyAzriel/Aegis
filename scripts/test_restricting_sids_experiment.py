"""
Time-boxed experiment on Windows Restricting SIDs for worker token.
Tests whether CPython and C-extensions can initialize under a token with SidsToRestrict,
and tests resulting file access rights.
"""

import sys
import os
import ctypes
import subprocess
from pathlib import Path

def test_restricting_sids():
    import win32api
    import win32security
    import win32process

    current_proc = win32api.GetCurrentProcess()
    token = win32security.OpenProcessToken(
        current_proc,
        win32security.TOKEN_DUPLICATE
        | win32security.TOKEN_ASSIGN_PRIMARY
        | win32security.TOKEN_QUERY
        | win32security.TOKEN_ADJUST_DEFAULT
    )

    # 1. Look up SIDs:
    # Everyone = S-1-1-0
    # Users = S-1-5-32-545
    # RESTRICTED = S-1-5-12
    everyone_sid = win32security.ConvertStringSidToSid("S-1-1-0")
    users_sid = win32security.ConvertStringSidToSid("S-1-5-32-545")
    restricted_sid = win32security.ConvertStringSidToSid("S-1-5-12")

    # Admins to deny
    admin_sid = win32security.ConvertStringSidToSid("S-1-5-32-544")

    print("[1] Testing CreateRestrictedToken with SidsToRestrict = [Everyone, Users]...")
    try:
        # SidsToRestrict expects a list of (SID, attributes) tuples
        restricting_sids = [
            (everyone_sid, 0),
            (users_sid, 0),
        ]
        deny_sids = [(admin_sid, 0)]

        r_token = win32security.CreateRestrictedToken(
            token,
            win32security.DISABLE_MAX_PRIVILEGE,
            deny_sids,
            [],
            restricting_sids,
        )
        print("  [SUCCESS] CreateRestrictedToken created with restricting SIDs!")
    except Exception as e:
        print(f"  [FAIL] CreateRestrictedToken failed: {e}")
        return

    # Now test launching a python child process with this restricted token
    base_exe = getattr(sys, "_base_executable", sys.executable)
    test_code = (
        "import sys, os\n"
        "for mod in ['hashlib', 'sqlite3', 'math', 'json', 'struct', 'PIL', 'numpy', 'onnxruntime', 'ctypes']:\n"
        "    try:\n"
        "        __import__(mod)\n"
        "        print(f'IMPORT_{mod}: OK')\n"
        "    except Exception as e:\n"
        "        print(f'IMPORT_{mod}: FAIL {e}')\n"
        "for p_name, path in [('DOCS', '~/Documents'), ('DESKTOP', '~/Desktop'), ('DOWNLOADS', '~/Downloads'), ('AEGIS_TOKEN', '~/.aegisrecover/auth_token'), ('AEGIS_KEY', '~/.aegisrecover/audit_key.bin')]:\n"
        "    full = os.path.expanduser(path)\n"
        "    try:\n"
        "        if os.path.isdir(full):\n"
        "            os.listdir(full)\n"
        "        else:\n"
        "            open(full, 'rb').read(10)\n"
        "        print(f'ACCESS_{p_name}: ALLOWED')\n"
        "    except Exception as e:\n"
        "        print(f'ACCESS_{p_name}: DENIED ({type(e).__name__})')\n"
    )

    print("[2] Spawning child process with restricted primary token...")
    advapi32 = ctypes.windll.advapi32
    kernel32 = ctypes.windll.kernel32

    class STARTUPINFOW(ctypes.Structure):
        _fields_ = [
            ("cb", ctypes.c_ulong),
            ("lpReserved", ctypes.c_wchar_p),
            ("lpDesktop", ctypes.c_wchar_p),
            ("lpTitle", ctypes.c_wchar_p),
            ("dwX", ctypes.c_ulong),
            ("dwY", ctypes.c_ulong),
            ("dwXSize", ctypes.c_ulong),
            ("dwYSize", ctypes.c_ulong),
            ("dwXCountChars", ctypes.c_ulong),
            ("dwYCountChars", ctypes.c_ulong),
            ("dwFillAttribute", ctypes.c_ulong),
            ("dwFlags", ctypes.c_ulong),
            ("wShowWindow", ctypes.c_ushort),
            ("cbReserved2", ctypes.c_ushort),
            ("lpReserved2", ctypes.c_void_p),
            ("hStdInput", ctypes.c_void_p),
            ("hStdOutput", ctypes.c_void_p),
            ("hStdError", ctypes.c_void_p),
        ]

    class PROCESS_INFORMATION(ctypes.Structure):
        _fields_ = [
            ("hProcess", ctypes.c_void_p),
            ("hThread", ctypes.c_void_p),
            ("dwProcessId", ctypes.c_ulong),
            ("dwThreadId", ctypes.c_ulong),
        ]

    sinfo = STARTUPINFOW()
    sinfo.cb = ctypes.sizeof(STARTUPINFOW)
    pinfo = PROCESS_INFORMATION()

    cmd = f'"{base_exe}" -c "{test_code}"'
    clean_env = os.environ.copy()
    clean_env["PYTHONPATH"] = os.pathsep.join(sys.path)
    env_str = "".join(f"{k}={v}\0" for k, v in clean_env.items()) + "\0"

    success = advapi32.CreateProcessAsUserW(
        int(r_token),
        None,
        cmd,
        None,
        None,
        False,
        0x00000400, # CREATE_UNICODE_ENVIRONMENT
        ctypes.c_wchar_p(env_str),
        None,
        ctypes.byref(sinfo),
        ctypes.byref(pinfo),
    )

    if success:
        print(f"  [SUCCESS] Child spawned with PID {pinfo.dwProcessId}")
        kernel32.WaitForSingleObject(pinfo.hProcess, 10000)
        exit_code = ctypes.c_ulong()
        kernel32.GetExitCodeProcess(pinfo.hProcess, ctypes.byref(exit_code))
        print(f"  Child exit code: {exit_code.value}")
        kernel32.CloseHandle(pinfo.hProcess)
        kernel32.CloseHandle(pinfo.hThread)
    else:
        err = ctypes.GetLastError()
        print(f"  [FAIL] CreateProcessAsUserW failed with error code {err}")

    win32api.CloseHandle(r_token)
    win32api.CloseHandle(token)

if __name__ == "__main__":
    test_restricting_sids()

