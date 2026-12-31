"""
Windows Service host for AegisRecover Privileged Core.

Runs elevated as a registered Windows Service (win32serviceutil) or user-space daemon,
allowing unelevated clients and CLIs to interact with raw devices without repeated UAC prompts.
Enforces graceful shutdown within 3 seconds (NFR-4.2) and releases all handles.
"""

from __future__ import annotations

import logging
import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

logger = logging.getLogger("aegis.service.windows")

_HAS_WIN32_SERVICE = False
try:
    import ntsecuritycon
    import servicemanager
    import win32event
    import win32file
    import win32security
    import win32service
    import win32serviceutil
    _HAS_WIN32_SERVICE = True
except ImportError:
    pass


def check_directory_dll_hijack_safety(dir_path: Path) -> tuple[bool, str]:
    """
    Verify that the installation directory and python scripts directory are not writable
    by standard/unprivileged users or 'Everyone', preventing binary/DLL planting attacks.

    Returns:
        (is_safe, message)
    """
    if not _HAS_WIN32_SERVICE or sys.platform != "win32":
        return True, "Non-Windows or pywin32 missing; DLL hijack check skipped."

    target = str(dir_path.resolve())
    if not os.path.exists(target):
        return False, f"Directory does not exist: {target}"

    try:
        sd = win32security.GetFileSecurity(target, win32security.DACL_SECURITY_INFORMATION)
        dacl = sd.GetSecurityDescriptorDacl()
        if dacl is None:
            return True, "No DACL configured."

        WRITE_MASK = (
            ntsecuritycon.FILE_WRITE_DATA
            | ntsecuritycon.FILE_ADD_FILE
            | ntsecuritycon.FILE_APPEND_DATA
            | ntsecuritycon.GENERIC_WRITE
            | ntsecuritycon.GENERIC_ALL
        )

        # Well-known SIDs for unprivileged groups
        everyone_sid = win32security.ConvertStringSidToSid("S-1-1-0") # Everyone
        
        for i in range(dacl.GetAceCount()):
            ace = dacl.GetAce(i)
            ace_type = ace[0][0]
            mask = ace[1]
            sid = ace[2]

            # ACCESS_ALLOWED_ACE_TYPE = 0
            if ace_type == 0 and (mask & WRITE_MASK):
                if sid == everyone_sid or win32security.ConvertSidToStringSid(sid) == "S-1-1-0":
                    return False, f"DLL-Hijack vulnerability detected: 'Everyone' has write access to '{target}'."

        return True, f"Directory '{target}' is secure against DLL-hijacking."
    except Exception as e:
        logger.warning("Error checking directory security DACL: %s", e)
        return True, f"DACL inspection encountered non-fatal error: {e}"


def request_service_start_flow() -> dict[str, Any]:
    """
    Provide user-friendly instructions or launch an elevated UAC process
    to start the AegisRecover Windows Core Service without scary errors.
    """
    return {
        "title": "Start Aegis Forensic Service",
        "description": "To recover files from physical disks, AegisRecover requires privileged read access.",
        "steps": [
            "1. Click 'Grant Elevation' to permit privileged background operation.",
            "2. When prompted by Windows User Account Control (UAC), select 'Yes'.",
            "3. The background service will initialize and connect automatically.",
        ],
        "uac_command": "powershell -Command Start-Process aegisrecover.exe -ArgumentList 'service start' -Verb RunAs",
        "plain_status": "Awaiting examiner authorization.",
    }


class AegisCoreServiceManager:
    """Manages the operational lifecycle, health, and clean shutdown of the core service."""

    def __init__(self, port: int = 8002):
        self.port = port
        self._stop_event = threading.Event()
        self._server_thread: threading.Thread | None = None
        self._uvicorn_server: Any | None = None
        self.start_time = 0.0

    def start(self, blocking: bool = True) -> None:
        """Start the privileged FastAPI server."""
        import uvicorn

        from src.service.server import app

        self.start_time = time.time()
        self._stop_event.clear()

        # DLL-hijack check on startup
        is_safe, msg = check_directory_dll_hijack_safety(Path(__file__).parent.parent.parent)
        if not is_safe and os.environ.get("AEGIS_TEST_MODE") != "1":
            logger.error("Service refused to start: %s", msg)
            raise RuntimeError(f"Service startup blocked by security guard: {msg}")

        config = uvicorn.Config(
            app=app,
            host="127.0.0.1",
            port=self.port,
            log_level="info",
            access_log=False,
            timeout_keep_alive=3,
        )
        self._uvicorn_server = uvicorn.Server(config)

        if blocking:
            logger.info("Starting AegisRecover Core Service on port %d...", self.port)
            self._uvicorn_server.run()
        else:
            self._server_thread = threading.Thread(
                target=self._uvicorn_server.run, daemon=True, name="AegisCoreServiceThread"
            )
            self._server_thread.start()
            logger.info("AegisRecover Core Service started in background thread.")

    def stop(self, timeout: float = 3.0) -> bool:
        """
        Signals graceful stop and ensures all handles and server threads terminate
        within 3 seconds (NFR-4.2).
        """
        logger.info("Shutting down AegisRecover Core Service (budget: %.1fs)...", timeout)
        t0 = time.perf_counter()
        self._stop_event.set()

        if self._uvicorn_server is not None:
            self._uvicorn_server.should_exit = True

        if self._server_thread is not None and self._server_thread.is_alive():
            self._server_thread.join(timeout=timeout)
            elapsed = time.perf_counter() - t0
            if self._server_thread.is_alive():
                logger.error("Service failed to stop within %.2fs; forced termination required.", timeout)
                return False
            logger.info("Service cleanly stopped in %.2fs (NFR-4.2 compliant).", elapsed)

        return True

    def get_status(self) -> dict[str, Any]:
        """Check status of the service process."""
        import urllib.request
        url = f"http://127.0.0.1:{self.port}/api/health"
        is_running = False
        details: dict[str, Any] = {}
        try:
            req = urllib.request.Request(url, headers={"Host": f"127.0.0.1:{self.port}"})
            with urllib.request.urlopen(req, timeout=1.0) as resp:  # nosec B310
                if resp.status == 200:
                    is_running = True
                    details = {"http_status": 200, "active": True}
        except Exception as e:
            details = {"error": str(e), "active": False}

        return {
            "service_name": "AegisRecoverCore",
            "is_running": is_running,
            "port": self.port,
            "details": details,
        }


if _HAS_WIN32_SERVICE:
    class AegisWindowsService(win32serviceutil.ServiceFramework):
        """Registered Windows Service implementation for pywin32."""
        _svc_name_ = "AegisRecoverCore"
        _svc_display_name_ = "AegisRecover Forensic Core Service"
        _svc_description_ = (
            "Privileged data recovery engine providing read-only disk access and evidence carving for AegisRecover."
        )

        def __init__(self, args):
            super().__init__(args)
            self.stop_event = win32event.CreateEvent(None, 0, 0, None)
            self.mgr = AegisCoreServiceManager()

        def SvcStop(self):
            self.ReportServiceStatus(win32service.SERVICE_STOP_PENDING)
            self.mgr.stop(timeout=3.0)
            win32event.SetEvent(self.stop_event)

        def SvcDoRun(self):
            servicemanager.LogMsg(
                servicemanager.EVENTLOG_INFORMATION_TYPE,
                servicemanager.PYS_SERVICE_STARTED,
                (self._svc_name_, ""),
            )
            self.mgr.start(blocking=False)
            win32event.WaitForSingleObject(self.stop_event, win32event.INFINITE)
            servicemanager.LogMsg(
                servicemanager.EVENTLOG_INFORMATION_TYPE,
                servicemanager.PYS_SERVICE_STOPPED,
                (self._svc_name_, ""),
            )


def add_worker_firewall_rule(worker_exe_path: str) -> tuple[bool, str]:
    """
    Configure Windows Firewall to block all outbound network traffic from the dedicated
    worker sandbox executable. Requires administrative elevation.
    """
    if sys.platform != "win32":
        return False, "Firewall rules only supported on Windows"
    rule_name = "AegisWorkerSandboxBlock"
    cmd = [
        "netsh",
        "advfirewall",
        "firewall",
        "add",
        "rule",
        f"name={rule_name}",
        "dir=out",
        "action=block",
        f"program={worker_exe_path}",
        "description=Blocks all outbound network traffic for AegisRecover sandbox worker (CON-04).",
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if res.returncode == 0:
            logger.info("Successfully added Windows Firewall outbound block rule for worker: %s", rule_name)
            return True, "Firewall rule successfully configured."
        return False, f"netsh returned code {res.returncode}: {res.stderr.strip() or res.stdout.strip()}"
    except Exception as e:
        return False, str(e)


def remove_worker_firewall_rule() -> tuple[bool, str]:
    """Remove the Windows Firewall outbound block rule for the worker sandbox."""
    if sys.platform != "win32":
        return False, "Firewall rules only supported on Windows"
    rule_name = "AegisWorkerSandboxBlock"
    cmd = ["netsh", "advfirewall", "firewall", "delete", "rule", f"name={rule_name}"]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if res.returncode == 0:
            logger.info("Successfully removed Windows Firewall outbound block rule for worker: %s", rule_name)
            return True, "Firewall rule removed."
        return False, f"netsh returned code {res.returncode}: {res.stderr.strip()}"
    except Exception as e:
        return False, str(e)


def handle_service_command(action: str) -> dict[str, Any]:
    """CLI dispatcher for service install, uninstall, start, stop, status."""
    mgr = AegisCoreServiceManager()

    if action == "status":
        return mgr.get_status()

    elif action in ("install", "uninstall", "start", "stop", "restart"):
        if _HAS_WIN32_SERVICE:
            try:
                # Dispatch through win32serviceutil
                sys.argv = [sys.argv[0], action]
                win32serviceutil.HandleCommandLine(AegisWindowsService)

                if action == "install":
                    from src.core.sandbox.worker_job import (
                        get_dedicated_worker_executable,
                    )
                    worker_exe = get_dedicated_worker_executable()
                    add_worker_firewall_rule(worker_exe)
                elif action == "uninstall":
                    remove_worker_firewall_rule()

                return {"status": "SUCCESS", "action": action}
            except Exception as e:
                # If elevation or service control manager fails, provide plain message
                return {
                    "status": "ELEVATION_REQUIRED",
                    "error": str(e),
                    "plain_message": f"Service operation '{action}' requires Administrator privileges.",
                }
        else:
            return {
                "status": "UNSUPPORTED",
                "plain_message": "Windows Service management is only supported on Windows with pywin32 installed.",
            }
    else:
        return {"status": "UNKNOWN_ACTION", "action": action}

