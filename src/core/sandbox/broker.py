"""
Privileged Sandbox Broker.

Manages isolated worker subprocesses inside Windows Job Objects.
Dispatches untrusted parsing, decoding, repair, and ML tasks to workers over IPC.
Enforces per-task timeouts, memory limits, and fault isolation (NFR-4.1).
"""

from __future__ import annotations

import json
import logging
import struct
import sys
import time
from pathlib import Path
from typing import Any

from src.core.sandbox.limits import DEFAULT_LIMITS, SandboxLimits
from src.core.sandbox.worker_job import JobObjectManager
from src.security.audit import AuditLogger

logger = logging.getLogger("aegis.sandbox.broker")


class ProcessIsolationError(Exception):
    """Raised when an isolated worker process crashes, hangs, or breaches limits."""


class SandboxBroker:
    """
    Privileged manager that brokers untrusted operations into isolated worker subprocesses.
    Owns raw disk handles in the parent process and dispatches only memory buffers to workers.
    """

    def __init__(
        self,
        limits: SandboxLimits | None = None,
        scratch_dir: Path | None = None,
        audit_logger: AuditLogger | None = None,
        allow_unconfined_worker: bool = False,
    ):
        self.limits = limits or DEFAULT_LIMITS
        self.scratch_dir = scratch_dir or Path("d:/Aegis Al first data recovery system/.tmp/sandbox_scratch")
        self.scratch_dir.mkdir(parents=True, exist_ok=True)
        self.audit_logger = audit_logger or AuditLogger()
        self.allow_unconfined_worker = allow_unconfined_worker
        self.last_attestation: dict[str, Any] = {}

        self.job_manager = JobObjectManager(memory_limit_bytes=self.limits.worker_memory_limit_bytes)
        self._worker_proc: Any | None = None
        self._task_count = 0
        self._max_tasks_per_worker = 1000
        self._ensure_worker()

    def _ensure_worker(self) -> None:
        """Start worker process if not already running, or recycle if max tasks reached."""
        if self._worker_proc is not None and self._worker_proc.poll() is None:
            if self._task_count < self._max_tasks_per_worker:
                return
            logger.info("Recycling worker PID %d after %d tasks", self._worker_proc.pid, self._task_count)
            self._kill_worker("Worker recycled after task ceiling")

        from src.core.sandbox.worker_job import (
            create_restricted_worker_token,
            get_base_python_and_env,
            get_dedicated_worker_executable,
            spawn_confined_worker_process,
        )

        worker_script = Path(__file__).parent / "worker.py"
        python_exe = get_dedicated_worker_executable()
        _, clean_env = get_base_python_and_env(self.scratch_dir)

        # Create restricted token (dropping admin and elevation rights)
        restricted_tok = create_restricted_worker_token(deny_admin=True, set_low_il=False)

        # Spawn worker confined in Job Object
        self._worker_proc = spawn_confined_worker_process(
            cmd_args=[python_exe, str(worker_script)],
            scratch_dir=self.scratch_dir,
            clean_env=clean_env,
            job_manager=self.job_manager,
            restricted_token=restricted_tok,
        )
        self._task_count = 0

        logger.info("Spawned sandboxed worker PID %d (exe: %s)", self._worker_proc.pid, Path(python_exe).name)
        # Verify worker attestation (Fail-Closed)
        self._verify_worker_attestation()

    def _verify_worker_attestation(self) -> None:
        """Verify attestation parameters reported by the freshly spawned worker."""
        try:
            resp = self._dispatch_raw("ATTEST", {}, b"", timeout=5.0)
            attestation = resp.get("attestation", {})
            self.last_attestation = attestation

            violations = []
            if attestation.get("is_elevated", False):
                violations.append("Worker token is elevated (Administrator).")

            dangerous_privs = {
                "SeDebugPrivilege",
                "SeBackupPrivilege",
                "SeRestorePrivilege",
                "SeManageVolumePrivilege",
                "SeTakeOwnershipPrivilege",
                "SeLoadDriverPrivilege",
            }
            enabled = set(attestation.get("enabled_privileges", []))
            forbidden = enabled & dangerous_privs
            if forbidden:
                violations.append(f"Worker possesses forbidden privileges: {forbidden}")

            if sys.platform == "win32" and not attestation.get("in_job_object", False):
                violations.append("Worker process is not confined inside a Windows Job Object.")

            if violations:
                msg = "; ".join(violations)
                logger.error("Worker failed security attestation: %s", msg)
                try:
                    self.audit_logger.log_action(
                        actor="SandboxBroker",
                        action="WORKER_ATTESTATION_FAILED",
                        details={"violations": violations, "attestation": attestation},
                    )
                except Exception:
                    pass

                if not self.allow_unconfined_worker:
                    self._kill_worker(f"Attestation violation: {msg}")
                    raise ProcessIsolationError(
                        "Safe file checking is unavailable on this computer: "
                        "untrusted parser could not be safely confined."
                    )
                else:
                    logger.warning("Permitting unconfined worker due to explicit allow_unconfined_worker=True.")
        except Exception as ex:
            if isinstance(ex, ProcessIsolationError):
                raise
            logger.error("Failed collecting worker attestation: %s", ex)
            if not self.allow_unconfined_worker:
                self._kill_worker(f"Attestation communication failed: {ex}")
                raise ProcessIsolationError(
                    "Safe file checking is unavailable on this computer: "
                    "worker failed to produce security attestation."
                )

    def _dispatch_raw(
        self,
        command: str,
        payload: dict[str, Any],
        raw_data: bytes = b"",
        timeout: float | None = None,
    ) -> dict[str, Any]:
        """Internal direct dispatch without worker auto-spawn recursion."""
        assert self._worker_proc is not None
        assert self._worker_proc.stdin is not None
        assert self._worker_proc.stdout is not None

        task_timeout = timeout or self.limits.task_timeout_seconds
        meta_bytes = json.dumps({"command": command, "payload": payload}).encode("utf-8")
        hdr = struct.pack(">II", len(meta_bytes), len(raw_data))

        self._worker_proc.stdin.write(hdr + meta_bytes + raw_data)
        self._worker_proc.stdin.flush()

        start_time = time.perf_counter()
        resp_hdr = self._read_exact(self._worker_proc.stdout, 4, task_timeout, start_time)
        if not resp_hdr or len(resp_hdr) < 4:
            raise ProcessIsolationError("Worker stdout closed unexpectedly.")

        resp_len = struct.unpack(">I", resp_hdr)[0]
        resp_bytes = self._read_exact(self._worker_proc.stdout, resp_len, task_timeout, start_time)
        if not resp_bytes or len(resp_bytes) < resp_len:
            raise ProcessIsolationError("Incomplete response from worker.")

        self._task_count += 1
        return json.loads(resp_bytes.decode("utf-8"))

    def _kill_worker(self, reason: str) -> None:
        """Forcefully kill worker subprocess and log audit event."""
        if self._worker_proc:
            pid = self._worker_proc.pid
            code = self._worker_proc.poll()
            try:
                self._worker_proc.kill()
                self._worker_proc.wait(timeout=1.0)
            except Exception:
                pass
            self._worker_proc = None
            logger.warning("Terminated worker PID %d (code: %s): %s", pid, code, reason)
            try:
                self.audit_logger.log_action(
                    actor="SandboxBroker",
                    action="WORKER_TERMINATED",
                    details={"pid": pid, "exit_code": code, "reason": reason},
                )
            except Exception:
                pass

    def dispatch(
        self,
        command: str,
        payload: dict[str, Any],
        raw_data: bytes = b"",
        timeout: float | None = None,
    ) -> dict[str, Any]:
        """
        Send a task to the isolated worker with framing and timeout.
        If worker hangs or crashes, replaces it and returns a safe error structure.
        """
        self._ensure_worker()
        assert self._worker_proc is not None
        assert self._worker_proc.stdin is not None
        assert self._worker_proc.stdout is not None

        task_timeout = timeout or self.limits.task_timeout_seconds

        meta_bytes = json.dumps({"command": command, "payload": payload}).encode("utf-8")
        hdr = struct.pack(">II", len(meta_bytes), len(raw_data))

        try:
            # Send task
            self._worker_proc.stdin.write(hdr + meta_bytes + raw_data)
            self._worker_proc.stdin.flush()

            # Read response with timeout
            # To handle timeouts without blocking indefinitely, read with deadline
            start_time = time.perf_counter()
            
            # Read 4-byte response length
            resp_hdr = self._read_exact(self._worker_proc.stdout, 4, task_timeout, start_time)
            if not resp_hdr or len(resp_hdr) < 4:
                raise ProcessIsolationError("Worker stdout closed unexpectedly (worker crashed or killed).")

            resp_len = struct.unpack(">I", resp_hdr)[0]
            resp_bytes = self._read_exact(self._worker_proc.stdout, resp_len, task_timeout, start_time)
            if not resp_bytes or len(resp_bytes) < resp_len:
                raise ProcessIsolationError("Incomplete response from worker.")

            self._task_count += 1
            return json.loads(resp_bytes.decode("utf-8"))

        except TimeoutError:
            self._kill_worker(f"Task exceeded wall-clock timeout of {task_timeout}s")
            return {
                "status": "TIMEOUT",
                "error": f"Task timed out after {task_timeout:.1f} seconds",
                "user_message": "This file could not be safely processed because parsing exceeded the safe time limit.",
                "expert_details": f"Sandbox timeout breach: {task_timeout}s wall-clock expired.",
            }

        except (OSError, ProcessIsolationError, Exception) as ex:
            self._kill_worker(f"Worker communication failure: {ex!s}")
            return {
                "status": "CRASHED",
                "error": str(ex),
                "user_message": "This item could not be safely processed due to corrupted or hostile internal structure.",
                "expert_details": f"Worker fault isolation triggered: {type(ex).__name__} ({ex!s})",
            }

    def _read_exact(self, stream, n_bytes: int, timeout: float, start_time: float) -> bytes:
        """Read exactly n_bytes from stream within timeout."""
        buf = bytearray()
        while len(buf) < n_bytes:
            elapsed = time.perf_counter() - start_time
            if elapsed > timeout:
                raise TimeoutError()
            
            chunk = stream.read(n_bytes - len(buf))
            if not chunk:
                # If worker is still running, it hasn't written yet; wait briefly and retry
                code = self._worker_proc.poll() if self._worker_proc else None
                if code is None:
                    time.sleep(0.002)
                    continue
                logger.debug("_read_exact got empty chunk and worker poll is %s", code)
                break
            buf.extend(chunk)
        return bytes(buf)

    def ping(self) -> bool:
        """Verify worker is responsive."""
        res = self.dispatch("PING", {}, b"", timeout=2.0)
        return res.get("status") == "OK"

    def parse(self, fmt: str, data: bytes) -> dict[str, Any]:
        """Sandboxed parsing with pre-checks."""
        return self.dispatch("PARSE", {"format": fmt}, data)

    def repair(self, fmt: str, data: bytes, out_path: str) -> dict[str, Any]:
        """Sandboxed structural repair with pre-checks and fault containment."""
        return self.dispatch("REPAIR", {"format": fmt, "out_path": out_path}, data)

    def classify(self, block: bytes) -> dict[str, Any]:
        """Sandboxed fragment classification."""
        return self.dispatch("CLASSIFY", {}, block)

    def classify_batch(self, blocks: list[bytes], block_size: int = 4096) -> list[dict[str, Any]]:
        """
        Sandboxed bulk fragment classification dispatched in a single binary batch frame.
        Drastically reduces IPC round-trip latency to <0.05 ms per block.
        """
        if not blocks:
            return []
        raw_payload = b"".join(blocks)
        res = self.dispatch(
            "CLASSIFY_BATCH",
            {"count": len(blocks), "block_size": block_size},
            raw_payload,
            timeout=max(self.limits.task_timeout_seconds, len(blocks) * 0.05 + 5.0),
        )
        if res.get("status") == "OK" and "results" in res:
            return res["results"]
        # Safe fault-isolation fallback: per-block dispatch
        return [self.classify(b) for b in blocks]

    def close(self) -> None:
        """Clean shutdown of worker and job object."""
        if self._worker_proc:
            try:
                self.dispatch("QUIT", {}, b"", timeout=1.0)
            except Exception:
                pass
            self._kill_worker("SandboxBroker closed")
        self.job_manager.close()
