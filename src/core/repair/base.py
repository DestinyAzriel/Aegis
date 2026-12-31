"""
Repair framework base interfaces for AegisRecover.

Non-Negotiables (AGENTS.md):
  - Source data is NEVER modified or overwritten.
  - REPAIRED_VERIFIED is set ONLY when an independent decoder fully loads the output.
  - REPAIRED_PARTIAL must state exact recovery fraction.
  - Fault isolation: any exception in a repairer yields FAILED and never stops the scan.
  - Plain-language messages for Simple Mode; expert details separately.
  - Bounded memory: no whole-file loads above REPAIR_MEMORY_CAP_BYTES.
  - Per-repair timeout: configurable, default 30 seconds.
"""

from __future__ import annotations

import hashlib
import signal
import threading
import time
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import List, Optional, Any

logger = logging.getLogger(__name__)

# Hard cap on in-memory data per repair operation (16 MB default).
# Repairers that need more must stream via file I/O.
REPAIR_MEMORY_CAP_BYTES: int = 16 * 1024 * 1024

# Per-repair wall-clock timeout in seconds.
REPAIR_TIMEOUT_SECONDS: int = 30


class IssueSeverity(str, Enum):
    """Severity level for a diagnosed issue."""

    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


@dataclass(frozen=True)
class Issue:
    """
    A single diagnosed structural problem in an artifact.

    Attributes:
        code:          Short machine-readable identifier (e.g. "JPEG_MISSING_EOI").
        offset:        Byte offset within the artifact where the issue was detected.
                       -1 if the issue is not offset-specific.
        severity:      Severity level.
        plain_message: User-facing description (Simple Mode): what happened and
                       what it means for recovery.  No jargon, no stack traces.
        expert_detail: Optional technical detail for Expert Mode.
    """

    code: str
    offset: int
    severity: IssueSeverity
    plain_message: str
    expert_detail: Optional[str] = None


@dataclass
class Diagnosis:
    """
    Result of a repairer's diagnose() call.

    Attributes:
        issues:       Ordered list of Issues found.
        is_healthy:   True when no ERROR/CRITICAL issues are present.
        summary:      Short plain-language summary (e.g. "File is complete and undamaged").
    """

    issues: List[Issue] = field(default_factory=list)

    @property
    def is_healthy(self) -> bool:
        """True when no error or critical issues are found."""
        return all(i.severity not in (IssueSeverity.ERROR, IssueSeverity.CRITICAL) for i in self.issues)

    @property
    def summary(self) -> str:
        if self.is_healthy:
            return "File is complete and undamaged."
        critical = [i for i in self.issues if i.severity == IssueSeverity.CRITICAL]
        errors = [i for i in self.issues if i.severity == IssueSeverity.ERROR]
        worst = critical or errors
        if worst:
            return worst[0].plain_message
        return f"Found {len(self.issues)} issue(s)."


@dataclass(frozen=True)
class RepairAction:
    """
    Records one concrete action taken during a repair operation.

    Attributes:
        description:   Human-readable description of the action.
        offset:        Byte offset where the action was applied (-1 if N/A).
        bytes_modified: Number of bytes changed (0 for deletions / structural changes).
    """

    description: str
    offset: int = -1
    bytes_modified: int = 0


class RepairStatus(str, Enum):
    """
    Outcome status of a repair attempt.

    NOT_NEEDED:        The artifact was already structurally valid.
    REPAIRED_VERIFIED: Repair succeeded; an independent decoder fully loaded the output.
    REPAIRED_PARTIAL:  File is usable but incomplete (recovered_fraction < 1.0).
    FAILED:            Repair could not produce a usable output.
    """

    NOT_NEEDED = "NOT_NEEDED"
    REPAIRED_VERIFIED = "REPAIRED_VERIFIED"
    REPAIRED_PARTIAL = "REPAIRED_PARTIAL"
    FAILED = "FAILED"


@dataclass
class RepairResult:
    """
    Result of a repairer's repair() call.

    Rules (AGENTS.md):
      - ``status = REPAIRED_VERIFIED`` only when ``verification_passed is True``.
      - ``status = REPAIRED_PARTIAL`` must set ``recovered_fraction`` in [0, 1).
      - ``output_sha256`` and ``output_blake3`` must be set for any non-FAILED result.
      - ``user_message`` must be plain English with no stack traces or error codes.

    Attributes:
        status:              Outcome (see RepairStatus).
        actions:             Ordered list of RepairActions taken.
        verification_method: Name of the independent decoder used (e.g. "Pillow.Image.open").
        verification_passed: True iff the independent decoder fully loaded the output.
        verification_detail: Short string from the decoder (e.g. dimensions, page count).
        output_sha256:       Hex SHA-256 of the repaired output file (None if FAILED).
        output_blake3:       Hex BLAKE3 of the repaired output file (None if FAILED or
                             blake3 is not installed).
        confidence:          Float [0, 1] — how confident the repairer is in the output.
        recovered_fraction:  Float [0, 1] — fraction of the file successfully recovered.
                             Must be set when status is REPAIRED_PARTIAL.
        user_message:        Plain-English outcome message for Simple Mode.
        expert_details:      Technical diagnostic string for Expert Mode.
        output_path:         Path to the repaired output file (None if FAILED).
        parent_artifact_id:  ID of the source artifact, for audit linkage.
        elapsed_seconds:     Wall-clock seconds spent on this repair.
    """

    status: RepairStatus
    actions: List[RepairAction] = field(default_factory=list)
    verification_method: Optional[str] = None
    verification_passed: bool = False
    verification_detail: Optional[str] = None
    output_sha256: Optional[str] = None
    output_blake3: Optional[str] = None
    confidence: float = 0.0
    recovered_fraction: float = 1.0
    user_message: str = ""
    expert_details: Optional[str] = None
    output_path: Optional[Path] = None
    parent_artifact_id: Optional[str] = None
    elapsed_seconds: float = 0.0


def _compute_hashes(path: Path) -> tuple[str, Optional[str]]:
    """
    Compute SHA-256 and (if available) BLAKE3 of *path*.

    Returns (sha256_hex, blake3_hex_or_None).
    """
    sha256 = hashlib.sha256()
    try:
        import blake3  # type: ignore[import]
        b3 = blake3.blake3()
        use_blake3 = True
    except ImportError:
        b3 = None
        use_blake3 = False

    with path.open("rb") as fh:
        while True:
            block = fh.read(1024 * 1024)
            if not block:
                break
            sha256.update(block)
            if use_blake3 and b3 is not None:
                b3.update(block)

    return sha256.hexdigest(), (b3.hexdigest() if use_blake3 and b3 else None)


class BaseRepairer(ABC):
    """
    Abstract base class for all structural repairers.

    Subclasses must implement:
        diagnose(data: bytes) -> Diagnosis
        _do_repair(data: bytes, out_path: Path) -> RepairResult

    Public entry point is ``repair(data, out_path)`` which wraps ``_do_repair``
    with timeout enforcement, exception isolation, and audit hashing.
    """

    #: Override in subclass to set a friendly name used in log messages.
    repairer_name: str = "BaseRepairer"

    def __init__(
        self,
        memory_cap: int = REPAIR_MEMORY_CAP_BYTES,
        timeout: int = REPAIR_TIMEOUT_SECONDS,
    ) -> None:
        self.memory_cap = memory_cap
        self.timeout = timeout

    @abstractmethod
    def diagnose(self, data: bytes) -> Diagnosis:
        """
        Inspect *data* and return a Diagnosis without modifying anything.

        Args:
            data: Raw bytes of the artifact to inspect.

        Returns:
            Diagnosis with a list of Issues found.
        """
        ...

    @abstractmethod
    def _do_repair(self, data: bytes, out_path: Path) -> RepairResult:
        """
        Attempt structural repair of *data*, writing the result to *out_path*.

        CONTRACT:
          - Never modify or delete *data* or any source file.
          - Write output ONLY to *out_path* (a pre-validated safe path).
          - Set ``status = REPAIRED_VERIFIED`` only when ``verification_passed = True``.
          - Set ``recovered_fraction`` when ``status = REPAIRED_PARTIAL``.

        Args:
            data:     Raw bytes of the artifact (capped to memory_cap if the
                      caller was unable to load the whole file).
            out_path: Destination path for the repaired file.

        Returns:
            RepairResult describing the outcome.
        """
        ...

    def repair(
        self,
        data: bytes,
        out_path: Path,
        parent_artifact_id: Optional[str] = None,
    ) -> RepairResult:
        """
        Public entry point: wraps _do_repair with timeout, exception isolation,
        and post-repair hashing.

        Args:
            data:               Raw bytes of the artifact to repair.
            out_path:           Destination path for the repaired file.
            parent_artifact_id: Optional ID of the originating artifact (for audit).

        Returns:
            RepairResult — never raises.
        """
        start = time.monotonic()
        result: RepairResult

        try:
            result = self._run_with_timeout(data, out_path)
        except Exception as exc:
            elapsed = time.monotonic() - start
            logger.exception(
                "%s: unhandled exception during repair of %s", self.repairer_name, out_path
            )
            return RepairResult(
                status=RepairStatus.FAILED,
                user_message=(
                    "We were unable to repair this file due to an unexpected error. "
                    "Try copying it to a different location, then try again. "
                    "You can copy the details below to send to support."
                ),
                expert_details=f"{type(exc).__name__}: {exc}",
                parent_artifact_id=parent_artifact_id,
                elapsed_seconds=elapsed,
            )

        elapsed = time.monotonic() - start
        result.elapsed_seconds = elapsed
        result.parent_artifact_id = parent_artifact_id

        # Post-repair hashing (only when output file exists)
        if result.status != RepairStatus.FAILED and out_path.exists():
            try:
                result.output_sha256, result.output_blake3 = _compute_hashes(out_path)
            except Exception as exc:
                logger.warning(
                    "%s: failed to hash output file %s: %s", self.repairer_name, out_path, exc
                )

        # Safety invariant: REPAIRED_VERIFIED requires a passing verification
        if result.status == RepairStatus.REPAIRED_VERIFIED and not result.verification_passed:
            logger.error(
                "%s: status=REPAIRED_VERIFIED but verification_passed=False — "
                "downgrading to FAILED (bug in repairer)", self.repairer_name
            )
            result.status = RepairStatus.FAILED
            result.user_message = (
                "The repaired file could not be independently verified. "
                "The original file may be too damaged to recover."
            )

        return result

    def _run_with_timeout(self, data: bytes, out_path: Path) -> RepairResult:
        """Run _do_repair with a wall-clock timeout."""
        result_holder: list[RepairResult] = []
        exc_holder: list[BaseException] = []

        def _target() -> None:
            try:
                result_holder.append(self._do_repair(data, out_path))
            except Exception as e:
                exc_holder.append(e)

        t = threading.Thread(target=_target, daemon=True)
        t.start()
        t.join(timeout=self.timeout)

        if t.is_alive():
            # Thread exceeded timeout; we cannot kill it cleanly in Python,
            # but we mark the result as FAILED and return.
            logger.warning(
                "%s: repair timed out after %ds for %s",
                self.repairer_name, self.timeout, out_path
            )
            return RepairResult(
                status=RepairStatus.FAILED,
                user_message=(
                    "We ran out of time trying to repair this file. "
                    "The file may be too large or too damaged. "
                    "Try again, or contact support with the details below."
                ),
                expert_details=f"Repair timed out after {self.timeout}s",
            )

        if exc_holder:
            raise exc_holder[0]

        if result_holder:
            return result_holder[0]

        return RepairResult(
            status=RepairStatus.FAILED,
            user_message="Repair produced no output. The file may be too damaged to recover.",
            expert_details="No result returned from _do_repair (unexpected).",
        )

