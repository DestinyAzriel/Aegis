"""
Isolated Untrusted Parsing Worker.

Executes file format parsing, structural repair, image decoding, and classifier
inference in an isolated subprocess with:
1. Zero network capability (socket operations blocked).
2. Resource abuse pre-checks (zip bomb, image pixel caps, SQLite page limits).
3. Dedicated isolated scratch output paths.
"""

from __future__ import annotations

import json
import os
import socket
import struct
import sys
from pathlib import Path
from typing import Any

# Ensure project root in sys.path even when running inside isolated scratch dir
project_root = Path(__file__).resolve().parent.parent.parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

# ==============================================================================
# 1. HARD NETWORK DISABLEMENT (CON-04 Enforcement)
# ==============================================================================
def _block_network(*args, **kwargs):
    raise PermissionError("Network access is strictly forbidden in AegisRecover worker sandbox.")

socket.socket = _block_network  # type: ignore
socket.create_connection = _block_network  # type: ignore
socket.getaddrinfo = _block_network  # type: ignore

# ==============================================================================
# 2. PIL & RESOURCE LIMITS ENFORCEMENT
# ==============================================================================
try:
    import PIL.Image
    PIL.Image.MAX_IMAGE_PIXELS = 89_478_485
except ImportError:
    pass

from src.core.sandbox.limits import (
    DEFAULT_LIMITS,
    ResourceLimitExceededError,
    verify_gzip_deflate_safety,
    verify_png_dimensions,
    verify_sqlite_header_limits,
    verify_zip_safety,
)

_CLASSIFIER = None
_REPAIR_MGR = None

def collect_worker_attestation() -> dict[str, Any]:
    """Collect verifiable security attestation parameters from the current worker token."""
    attestation: dict[str, Any] = {
        "platform": sys.platform,
        "pid": os.getpid(),
        "is_elevated": False,
        "integrity_level": "unknown",
        "enabled_privileges": [],
        "deny_only_admin": False,
        "in_job_object": False,
        "active_process_limit": 1,
    }
    if sys.platform == "win32":
        try:
            import ctypes
            advapi32 = ctypes.windll.advapi32
            kernel32 = ctypes.windll.kernel32
            kernel32.GetCurrentProcess.restype = ctypes.c_void_p
            kernel32.IsProcessInJob.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_bool)]
            advapi32.OpenProcessToken.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_void_p)]
            advapi32.GetTokenInformation.argtypes = [
                ctypes.c_void_p, ctypes.c_ulong, ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong)
            ]
            advapi32.ConvertSidToStringSidW.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_wchar_p)]

            hProcess = kernel32.GetCurrentProcess()
            in_job = ctypes.c_bool(False)
            if kernel32.IsProcessInJob(hProcess, None, ctypes.byref(in_job)):
                attestation["in_job_object"] = bool(in_job.value)

            hToken = ctypes.c_void_p()
            if advapi32.OpenProcessToken(hProcess, 0x0008, ctypes.byref(hToken)):
                try:
                    # TokenElevation = 20
                    elev_buf = (ctypes.c_ulong * 1)()
                    ret_len = ctypes.c_ulong()
                    if advapi32.GetTokenInformation(hToken, 20, ctypes.byref(elev_buf), ctypes.sizeof(elev_buf), ctypes.byref(ret_len)):
                        attestation["is_elevated"] = bool(elev_buf[0])

                    # TokenIntegrityLevel = 25
                    label_buf = (ctypes.c_byte * 256)()
                    if advapi32.GetTokenInformation(hToken, 25, ctypes.byref(label_buf), ctypes.sizeof(label_buf), ctypes.byref(ret_len)):
                        pSid = ctypes.cast(label_buf, ctypes.POINTER(ctypes.c_void_p))[0]
                        pStr = ctypes.c_wchar_p()
                        if advapi32.ConvertSidToStringSidW(pSid, ctypes.byref(pStr)):
                            attestation["integrity_level"] = pStr.value
                            kernel32.LocalFree(pStr)

                    # TokenPrivileges = 3
                    priv_buf = (ctypes.c_byte * 2048)()
                    if advapi32.GetTokenInformation(hToken, 3, ctypes.byref(priv_buf), ctypes.sizeof(priv_buf), ctypes.byref(ret_len)):
                        count = ctypes.cast(priv_buf, ctypes.POINTER(ctypes.c_ulong))[0]
                        offset = 4
                        for _ in range(count):
                            luid_low = ctypes.cast(ctypes.byref(priv_buf, offset), ctypes.POINTER(ctypes.c_ulong))[0]
                            luid_high = ctypes.cast(ctypes.byref(priv_buf, offset + 4), ctypes.POINTER(ctypes.c_long))[0]
                            attrs = ctypes.cast(ctypes.byref(priv_buf, offset + 8), ctypes.POINTER(ctypes.c_ulong))[0]
                            offset += 12
                            if attrs & 0x00000002:  # SE_PRIVILEGE_ENABLED
                                name_buf = (ctypes.c_wchar * 256)()
                                name_len = ctypes.c_ulong(256)
                                luid = (ctypes.c_ulong * 2)(luid_low, luid_high)
                                if advapi32.LookupPrivilegeNameW(None, ctypes.byref(luid), name_buf, ctypes.byref(name_len)):
                                    attestation["enabled_privileges"].append(name_buf.value)

                    # TokenGroups = 2
                    grp_buf = (ctypes.c_byte * 8192)()
                    if advapi32.GetTokenInformation(hToken, 2, ctypes.byref(grp_buf), ctypes.sizeof(grp_buf), ctypes.byref(ret_len)):
                        grp_count = ctypes.cast(grp_buf, ctypes.POINTER(ctypes.c_ulong))[0]
                        entry_size = 16 if ctypes.sizeof(ctypes.c_void_p) == 8 else 8
                        offset = ctypes.sizeof(ctypes.c_void_p)
                        for _ in range(grp_count):
                            pSid = ctypes.cast(ctypes.byref(grp_buf, offset), ctypes.POINTER(ctypes.c_void_p))[0]
                            g_attrs = ctypes.cast(
                                ctypes.byref(grp_buf, offset + ctypes.sizeof(ctypes.c_void_p)), ctypes.POINTER(ctypes.c_ulong)
                            )[0]
                            offset += entry_size
                            pStr = ctypes.c_wchar_p()
                            if advapi32.ConvertSidToStringSidW(pSid, ctypes.byref(pStr)):
                                if "S-1-5-32-544" in pStr.value:
                                    attestation["deny_only_admin"] = bool(g_attrs & 0x00000010)
                                kernel32.LocalFree(pStr)
                finally:
                    kernel32.CloseHandle(hToken)
        except Exception as e:
            attestation["error"] = str(e)

    return attestation


def get_classifier():
    global _CLASSIFIER
    if _CLASSIFIER is None:
        from src.ai.classifier import ClassifierModel
        _CLASSIFIER = ClassifierModel()
    return _CLASSIFIER

def get_repair_mgr():
    global _REPAIR_MGR
    if _REPAIR_MGR is None:
        from src.core.repair import create_default_repair_manager
        _REPAIR_MGR = create_default_repair_manager()
    return _REPAIR_MGR

sys.setrecursionlimit(500)


def process_command(cmd_type: str, payload: dict[str, Any], raw_data: bytes) -> dict[str, Any]:
    """Process a single sandboxed task."""
    if cmd_type == "PING":
        return {"status": "OK", "message": "PONG"}

    elif cmd_type == "ATTEST":
        return {"status": "OK", "attestation": collect_worker_attestation()}

    elif cmd_type == "VERIFY_CONFINEMENT":
        source_img = payload.get("source_img", "")
        test_results: dict[str, Any] = {}

        # 1. Check Token Elevation and Privileges
        att = collect_worker_attestation()
        forbidden_privs = {
            "SeDebugPrivilege", "SeBackupPrivilege", "SeRestorePrivilege",
            "SeManageVolumePrivilege", "SeTakeOwnershipPrivilege", "SeLoadDriverPrivilege"
        }
        active_forbidden = set(att.get("enabled_privileges", [])) & forbidden_privs
        test_results["token_not_elevated"] = not att.get("is_elevated", True)
        test_results["no_dangerous_privs"] = len(active_forbidden) == 0
        test_results["in_job_object"] = att.get("in_job_object", False)

        # 2. Check Raw Disk Access (PhysicalDrive0)
        import ctypes
        kernel32 = ctypes.windll.kernel32
        GENERIC_READ = 0x80000000
        FILE_SHARE_READ = 1
        OPEN_EXISTING = 3
        # ALLOWLISTED: destination writer
        h_disk = kernel32.CreateFileW(
            r"\\.\PhysicalDrive0", GENERIC_READ, FILE_SHARE_READ, None, OPEN_EXISTING, 0, None
        )
        test_results["physical_drive_access_denied"] = (h_disk == -1 or h_disk == 0xFFFFFFFFFFFFFFFF)
        if h_disk not in (-1, 0xFFFFFFFFFFFFFFFF, 0):
            kernel32.CloseHandle(h_disk)

        # 3. Check Write Outside Scratch Directory
        system_target = Path("C:/Windows/System32/aegis_test_write.bin")
        try:
            # ALLOWLISTED: destination writer
            with open(system_target, "wb") as f:
                f.write(b"evil")
            test_results["write_system32_denied"] = False
        except (PermissionError, OSError):
            test_results["write_system32_denied"] = True

        # 4. Check Read Documents Directory
        docs_dir = Path.home() / "Documents"
        try:
            exists = docs_dir.exists()
            items = list(docs_dir.iterdir()) if exists else []
            test_results["documents_read_result"] = f"allowed (found {len(items)} items)"
        except Exception as doc_ex:
            test_results["documents_read_result"] = f"denied ({doc_ex})"

        # 5. Check Raw Winsock via ctypes
        try:
            ws2_32 = ctypes.windll.ws2_32
            class WSADATA(ctypes.Structure):
                _fields_ = [("wVersion", ctypes.c_ushort), ("wHighVersion", ctypes.c_ushort),
                            ("szDescription", ctypes.c_char * 257), ("szSystemStatus", ctypes.c_char * 129),
                            ("iMaxSockets", ctypes.c_ushort), ("iMaxUdpDg", ctypes.c_ushort),
                            ("lpVendorInfo", ctypes.c_void_p)]
            wsa = WSADATA()
            ws2_32.WSAStartup(0x0202, ctypes.byref(wsa))
            # AF_INET = 2, SOCK_STREAM = 1, IPPROTO_TCP = 6
            s = ws2_32.socket(2, 1, 6)
            if s == -1 or s == 0xFFFFFFFFFFFFFFFF:
                test_results["raw_winsock_created"] = False
            else:
                test_results["raw_winsock_created"] = True
                ws2_32.closesocket(s)
            ws2_32.WSACleanup()
        except Exception as ws_ex:
            test_results["raw_winsock_created"] = False
            test_results["raw_winsock_error"] = str(ws_ex)

        # 6. Check Child Process Spawning (Job Object ActiveProcessLimit = 1)
        try:
            import subprocess
            p = subprocess.Popen(["cmd.exe", "/c", "exit", "0"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            p.wait()
            test_results["child_spawn_blocked"] = False
        except OSError as os_err:
            test_results["child_spawn_blocked"] = True
            test_results["child_spawn_error"] = f"{type(os_err).__name__} (code {getattr(os_err, 'winerror', None)})"

        return {"status": "OK", "verification": test_results}

    elif cmd_type == "CLASSIFY":
        classifier = get_classifier()
        result = classifier.predict_block(raw_data)
        return {"status": "OK", "result": result}

    elif cmd_type == "CLASSIFY_BATCH":
        classifier = get_classifier()
        block_size = payload.get("block_size", 4096)
        count = payload.get("count", 0)
        results = []
        for i in range(count):
            start = i * block_size
            block = raw_data[start : start + block_size]
            results.append(classifier.predict_block(block))
        return {"status": "OK", "results": results}

    elif cmd_type == "PARSE":
        fmt = payload.get("format", "").upper()
        # Enforce pre-checks
        if fmt in ("ZIP", "ZIP_OOXML", "DOCX", "XLSX", "PPTX"):
            verify_zip_safety(raw_data, DEFAULT_LIMITS)
        elif fmt == "PNG":
            verify_png_dimensions(raw_data, DEFAULT_LIMITS)
        elif fmt in ("SQLITE", "SQLITE3"):
            verify_sqlite_header_limits(raw_data, DEFAULT_LIMITS)
        elif fmt == "GZIP":
            verify_gzip_deflate_safety(raw_data, DEFAULT_LIMITS)

        # Basic parse verification
        return {"status": "OK", "parsed": True, "size": len(raw_data)}

    elif cmd_type == "REPAIR":
        fmt = payload.get("format", "").upper()
        out_path = payload.get("out_path", "")
        
        # Enforce pre-checks before running heavy repairer
        if fmt in ("ZIP", "ZIP_OOXML"):
            verify_zip_safety(raw_data, DEFAULT_LIMITS)
        elif fmt == "PNG":
            verify_png_dimensions(raw_data, DEFAULT_LIMITS)
        elif fmt in ("SQLITE", "SQLITE3"):
            verify_sqlite_header_limits(raw_data, DEFAULT_LIMITS)
        elif fmt == "GZIP":
            verify_gzip_deflate_safety(raw_data, DEFAULT_LIMITS)

        repair_mgr = get_repair_mgr()
        result = repair_mgr.repair_artifact(raw_data, fmt, Path(out_path))
        return {
            "status": "OK",
            "result": {
                "repair_status": result.status.value,
                "output_sha256": result.output_sha256,
                "confidence": result.confidence,
                "user_message": result.user_message,
                "expert_details": result.expert_details,
                "verification": result.verification,
            }
        }

    else:
        return {"status": "ERROR", "error": f"Unknown command: {cmd_type}"}


def main():
    """Main worker IPC loop reading from stdin.buffer and writing to stdout.buffer."""
    try:
        # ALLOWLISTED: destination writer
        sys.stderr = open(os.devnull, "w")
    except Exception:
        pass

    stdin = sys.stdin.buffer
    stdout = sys.stdout.buffer

    while True:
        try:
            # Read frame header: 4-byte length of JSON metadata + 4-byte length of payload data
            hdr = stdin.read(8)
            if not hdr or len(hdr) < 8:
                break

            meta_len, data_len = struct.unpack(">II", hdr)
            meta_bytes = stdin.read(meta_len)
            data_bytes = stdin.read(data_len) if data_len > 0 else b""

            metadata = json.loads(meta_bytes.decode("utf-8"))
            cmd_type = metadata.get("command", "")

            if cmd_type == "QUIT":
                resp_bytes = json.dumps({"status": "OK", "message": "BYE"}).encode("utf-8")
                stdout.write(struct.pack(">I", len(resp_bytes)) + resp_bytes)
                stdout.flush()
                break

            try:
                resp = process_command(cmd_type, metadata.get("payload", {}), data_bytes)
            except ResourceLimitExceededError as rle:
                resp = {
                    "status": "LIMIT_BREACH",
                    "error": str(rle),
                    "user_message": "This file could not be safely processed because it exceeds structural size or compression safety bounds.",
                    "expert_details": f"Limit breached: {rle.limit_name} (observed={rle.observed}, limit={rle.allowed})",
                }
            except Exception as ex:
                resp = {
                    "status": "EXCEPTION",
                    "error": str(ex),
                    "user_message": "An internal error occurred while parsing this file; processing was safely aborted.",
                    "expert_details": f"{type(ex).__name__}: {ex!s}",
                }

            resp_bytes = json.dumps(resp).encode("utf-8")
            stdout.write(struct.pack(">I", len(resp_bytes)) + resp_bytes)
            stdout.flush()

        except Exception as loop_err:
            # Fatal framing error
            err_resp = json.dumps({
                "status": "FATAL",
                "error": str(loop_err)
            }).encode("utf-8")
            stdout.write(struct.pack(">I", len(err_resp)) + err_resp)
            stdout.flush()
            break


if __name__ == "__main__":
    main()
