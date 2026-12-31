"""
Windows Job Object and process security wrapper.

Enforces:
- Hard process memory caps (JOB_OBJECT_LIMIT_PROCESS_MEMORY)
- Process tree termination on parent exit (JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE)
- Prevention of subprocess spawning (JOB_OBJECT_LIMIT_ACTIVE_PROCESS = 1)
- Dropped administrative privileges via restricted token where available
"""

from __future__ import annotations

import logging
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

logger = logging.getLogger("aegis.sandbox.job")

# Windows-specific handles and structures
_HAS_WIN32 = False
try:
    import win32api
    import win32con
    import win32event
    import win32job
    import win32process
    import win32security
    _HAS_WIN32 = True
except ImportError:
    pass


class JobObjectManager:
    """Manages creation, configuration, and assignment of Windows Job Objects."""

    def __init__(self, memory_limit_bytes: int = 512 * 1024 * 1024):
        self.memory_limit_bytes = memory_limit_bytes
        self.job_handle: Any | None = None
        self._is_active = False

        if _HAS_WIN32 and sys.platform == "win32":
            try:
                self.job_handle = win32job.CreateJobObject(None, "")
                info = win32job.QueryInformationJobObject(
                    self.job_handle, win32job.JobObjectExtendedLimitInformation
                )
                
                # Configure limit flags
                limit_flags = (
                    win32job.JOB_OBJECT_LIMIT_PROCESS_MEMORY
                    | win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
                    | win32job.JOB_OBJECT_LIMIT_ACTIVE_PROCESS
                )
                info["BasicLimitInformation"]["LimitFlags"] = limit_flags
                info["ProcessMemoryLimit"] = self.memory_limit_bytes
                # Enforce strictly 1 active process in the job object.
                # Workers are launched directly via sys._base_executable with PYTHONPATH,
                # bypassing the venv launcher shim so that ActiveProcessLimit = 1 is strictly enforced.
                info["BasicLimitInformation"]["ActiveProcessLimit"] = 1
                
                win32job.SetInformationJobObject(
                    self.job_handle,
                    win32job.JobObjectExtendedLimitInformation,
                    info,
                )
                self._is_active = True
                logger.info(
                    "Initialized Windows Job Object with %d MB memory limit and kill-on-close",
                    self.memory_limit_bytes // (1024 * 1024),
                )
            except Exception as e:
                logger.warning("Failed to configure Windows Job Object: %s. Falling back to process monitoring.", e)
                self.job_handle = None

    @property
    def is_active(self) -> bool:
        return self._is_active and self.job_handle is not None

    def assign_process(self, process_handle_or_pid: Any) -> bool:
        """Assign a spawned worker subprocess to this Job Object."""
        if not self.is_active or not _HAS_WIN32:
            return False

        try:
            # If a subprocess.Popen object was passed
            if hasattr(process_handle_or_pid, "_handle") and process_handle_or_pid._handle:
                h_proc = int(process_handle_or_pid._handle)
                win32job.AssignProcessToJobObject(self.job_handle, h_proc)
            elif isinstance(process_handle_or_pid, int):
                # Try assigning directly as handle, else open as PID
                try:
                    win32job.AssignProcessToJobObject(self.job_handle, process_handle_or_pid)
                except Exception:
                    h_proc = win32api.OpenProcess(0x1F0FFF, False, process_handle_or_pid)
                    win32job.AssignProcessToJobObject(self.job_handle, h_proc)
            else:
                win32job.AssignProcessToJobObject(self.job_handle, process_handle_or_pid)

            logger.debug("Successfully assigned worker process to Job Object.")
            return True
        except Exception as e:
            logger.error("Failed to assign process to Job Object: %s", e)
            return False

    def close(self) -> None:
        """Close the job object handle. Triggers kill-on-close for all member processes."""
        if self.job_handle and _HAS_WIN32:
            try:
                win32api.CloseHandle(self.job_handle)
            except Exception:
                pass
            self.job_handle = None
            self._is_active = False


def create_restricted_worker_token(deny_admin: bool = True, set_low_il: bool = False) -> Any | None:
    """
    Attempt to create a restricted primary token dropping administrative SIDs and privileges.
    If deny_admin is True, explicitly adds BUILTIN\\Administrators to deny-only groups.
    If set_low_il is True, sets Low Mandatory Integrity Level (S-1-16-4096).
    """
    if not _HAS_WIN32 or sys.platform != "win32":
        return None

    try:
        current_proc = win32api.GetCurrentProcess()
        h_token = win32security.OpenProcessToken(
            current_proc,
            win32security.TOKEN_DUPLICATE
            | win32security.TOKEN_ASSIGN_PRIMARY
            | win32security.TOKEN_QUERY
            | win32security.TOKEN_ADJUST_DEFAULT,
        )

        deny_sids = []
        if deny_admin:
            try:
                groups = win32security.GetTokenInformation(h_token, win32security.TokenGroups)
                for g_sid, _ in groups:
                    if win32security.ConvertSidToStringSid(g_sid) == "S-1-5-32-544":
                        deny_sids.append((g_sid, 0))
                        break
            except Exception as grp_err:
                logger.debug("Could not inspect TokenGroups for admin SID: %s", grp_err)

        restricted_token = win32security.CreateRestrictedToken(
            h_token,
            win32security.DISABLE_MAX_PRIVILEGE,
            deny_sids,
            [],
            [],
        )
        win32api.CloseHandle(h_token)

        if set_low_il:
            try:
                low_sid = win32security.ConvertStringSidToSid("S-1-16-4096")
                win32security.SetTokenInformation(
                    restricted_token,
                    win32security.TokenIntegrityLevel,
                    (low_sid, win32security.SE_GROUP_INTEGRITY),
                )
                logger.debug("Configured Low Integrity level on restricted token.")
            except Exception as il_err:
                logger.debug("Unable to set Low Integrity level: %s", il_err)

        return restricted_token
    except Exception as e:
        logger.debug("CreateRestrictedToken unavailable in current execution context: %s", e)
        return None


def get_dedicated_worker_executable() -> str:
    """
    Returns path to a dedicated copy of Python named 'aegis_worker_sandbox.exe'.
    This ensures that Windows Firewall rules, process auditing, and security
    controls isolate the sandbox worker without affecting the user's main Python.
    """
    base_exe = getattr(sys, "_base_executable", sys.executable)
    if not os.path.exists(base_exe):
        base_exe = sys.executable

    target_dir = Path("d:/Aegis Al first data recovery system/.tmp/sandbox_bin")
    target_dir.mkdir(parents=True, exist_ok=True)
    worker_exe = target_dir / "aegis_worker_sandbox.exe"

    try:
        base_path = Path(base_exe)
        if not worker_exe.exists() or worker_exe.stat().st_size != base_path.stat().st_size:
            import shutil
            shutil.copy2(base_path, worker_exe)
        return str(worker_exe)
    except Exception as ex:
        logger.debug("Could not copy dedicated worker executable: %s; using base exe", ex)
        return base_exe


class ConfinedWorkerProcess:
    """Wraps a worker process created via CreateProcessAsUserW with standard process semantics."""

    def __init__(self, h_process: int, h_thread: int, pid: int, stdin_pipe: Any, stdout_pipe: Any):
        self.h_process = h_process
        self.h_thread = h_thread
        self.pid = pid
        self.stdin = stdin_pipe
        self.stdout = stdout_pipe
        self._returncode: int | None = None

    def poll(self) -> int | None:
        if self._returncode is not None:
            return self._returncode
        if _HAS_WIN32 and sys.platform == "win32":
            code = win32process.GetExitCodeProcess(self.h_process)
            if code != 259:  # STILL_ACTIVE
                self._returncode = code
                return code
            return None
        return 0

    def wait(self, timeout: float | None = None) -> int:
        if self._returncode is not None:
            return self._returncode
        if _HAS_WIN32 and sys.platform == "win32":
            ms = int(timeout * 1000) if timeout else win32con.INFINITE
            win32event.WaitForSingleObject(self.h_process, ms)
            self._returncode = win32process.GetExitCodeProcess(self.h_process)
            return self._returncode or 0
        return 0

    def kill(self) -> None:
        if _HAS_WIN32 and sys.platform == "win32":
            try:
                win32process.TerminateProcess(self.h_process, 1)
            except Exception:
                pass
            self._returncode = 1
        try:
            self.stdin.close()
        except Exception:
            pass
        try:
            self.stdout.close()
        except Exception:
            pass

    def __del__(self) -> None:
        if _HAS_WIN32 and sys.platform == "win32":
            try:
                win32api.CloseHandle(self.h_process)
            except Exception:
                pass
            try:
                win32api.CloseHandle(self.h_thread)
            except Exception:
                pass


def spawn_confined_worker_process(
    cmd_args: list[str],
    scratch_dir: Path,
    clean_env: dict[str, str],
    job_manager: JobObjectManager,
    restricted_token: Any | None = None,
) -> Any:
    """
    Launch a sandboxed worker process using CreateProcessAsUserW under a restricted token
    in a suspended state, assign it to the Job Object, and resume execution.
    Falls back to standard subprocess.Popen inside Job Object if restricted token launch fails.
    """
    if _HAS_WIN32 and sys.platform == "win32" and restricted_token is not None:
        import _winapi
        import ctypes
        import msvcrt

        advapi32 = ctypes.windll.advapi32
        kernel32 = ctypes.windll.kernel32

        p2cread, p2cwrite = _winapi.CreatePipe(None, 0)
        c2pread, c2pwrite = _winapi.CreatePipe(None, 0)

        # Open dedicated NUL handle for child stderr to prevent traceback leak into binary IPC pipe
        # ALLOWLISTED: destination writer
        h_nul = kernel32.CreateFileW(
            "NUL",
            0x40000000,  # GENERIC_WRITE
            0x00000002,  # FILE_SHARE_WRITE
            None,
            3,           # OPEN_EXISTING
            0x00000080,  # FILE_ATTRIBUTE_NORMAL
            None,
        )

        # Child ends inherit; parent ends do not
        kernel32.SetHandleInformation(p2cread, 1, 1)
        kernel32.SetHandleInformation(c2pwrite, 1, 1)
        if h_nul and h_nul != -1:
            kernel32.SetHandleInformation(h_nul, 1, 1)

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
        sinfo.dwFlags = 0x00000100  # STARTF_USESTDHANDLES
        sinfo.hStdInput = p2cread
        sinfo.hStdOutput = c2pwrite
        sinfo.hStdError = h_nul if (h_nul and h_nul != -1) else c2pwrite

        pinfo = PROCESS_INFORMATION()

        cmd_str = subprocess.list2cmdline(cmd_args)
        env_str = "".join(f"{k}={v}\0" for k, v in clean_env.items()) + "\0"

        # Flags: CREATE_SUSPENDED (0x4), CREATE_NO_WINDOW (0x8000000), CREATE_UNICODE_ENVIRONMENT (0x400)
        creation_flags = 0x00000004 | 0x08000000 | 0x00000400

        success = advapi32.CreateProcessAsUserW(
            int(restricted_token),
            None,
            cmd_str,
            None,
            None,
            True,  # inherit pipe handles
            creation_flags,
            ctypes.c_wchar_p(env_str),
            str(scratch_dir),
            ctypes.byref(sinfo),
            ctypes.byref(pinfo),
        )

        if h_nul and h_nul != -1:
            kernel32.CloseHandle(h_nul)

        if success:
            # 1. Assign process to Job Object BEFORE resuming thread (strict containment)
            if job_manager.is_active:
                job_manager.assign_process(pinfo.hProcess)

            # 2. Close child pipe ends in parent process
            _winapi.CloseHandle(p2cread)
            _winapi.CloseHandle(c2pwrite)

            # 3. Resume main thread
            kernel32.ResumeThread(pinfo.hThread)

            w_pipe = open(msvcrt.open_osfhandle(p2cwrite, os.O_WRONLY), "wb", -1)
            r_pipe = open(msvcrt.open_osfhandle(c2pread, os.O_RDONLY), "rb", -1)

            logger.info("Spawned restricted worker PID %d via CreateProcessAsUserW", pinfo.dwProcessId)
            return ConfinedWorkerProcess(
                h_process=pinfo.hProcess,
                h_thread=pinfo.hThread,
                pid=pinfo.dwProcessId,
                stdin_pipe=w_pipe,
                stdout_pipe=r_pipe,
            )
        else:
            err = ctypes.GetLastError()
            logger.warning("CreateProcessAsUserW failed (error %d); falling back to Popen", err)
            try:
                _winapi.CloseHandle(p2cread)
                _winapi.CloseHandle(p2cwrite)
                _winapi.CloseHandle(c2pread)
                _winapi.CloseHandle(c2pwrite)
            except Exception:
                pass

    # Fallback to standard Popen attached to Job Object
    proc = subprocess.Popen(
        cmd_args,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        cwd=str(scratch_dir),
        env=clean_env,
        bufsize=0,
    )
    if job_manager.is_active:
        job_manager.assign_process(proc)
    return proc


def get_base_python_and_env(scratch_dir: Path) -> tuple[str, dict[str, str]]:
    """
    Return the base Python interpreter executable and an environment dictionary with PYTHONPATH
    configured so that no launcher shim process is spawned, permitting ActiveProcessLimit = 1.
    """
    base_exe = getattr(sys, "_base_executable", sys.executable)
    if not os.path.exists(base_exe):
        base_exe = sys.executable

    clean_env = os.environ.copy()
    for key in list(clean_env.keys()):
        if "TOKEN" in key or "SECRET" in key or "KEY" in key or "PASSWORD" in key:
            clean_env.pop(key, None)
    clean_env["AEGIS_SCRATCH_DIR"] = str(scratch_dir)

    # Ensure all venv packages and source paths are present in PYTHONPATH
    paths = list(sys.path)
    clean_env["PYTHONPATH"] = os.pathsep.join(paths)
    return base_exe, clean_env
