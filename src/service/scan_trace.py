"""
Structured scan telemetry for AegisRecover (Part A1 instrumentation).

Records exact device open paths, elevation, geometry, partition tables,
filesystem walk stats (including FAT/exFAT deleted & LFN counters), carving ranges,
stage byte counts, artifact source counts, fallbacks, and filter/dedup reductions.

SECURITY & EVIDENCE GUARANTEE:
- Never stores file contents, resident bytes, or secrets.
- Persists JSON per recovery under the scratch case folder so every scan is auditable.
"""

from __future__ import annotations

import ctypes
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
from typing import Any, Dict, List, Optional

from src.core.paths import get_worker_scratch_dir_path

_WINERROR_RE = re.compile(r"\[WinError\s+(-?\d+)\]|WinError[=:\s]+(-?\d+)", re.IGNORECASE)


def is_process_elevated() -> bool:
    """Return True if the current process runs with administrator/root privileges."""
    if os.name == "nt":
        try:
            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        except Exception:
            return False
    geteuid = getattr(os, "geteuid", None)
    if callable(geteuid):
        try:
            return int(geteuid()) == 0
        except Exception:
            return False
    return False


def extract_windows_error_code(exc: BaseException) -> Optional[int]:
    """Extract Win32 error code from an exception when available."""
    winerror = getattr(exc, "winerror", None)
    if isinstance(winerror, int):
        return winerror
    match = _WINERROR_RE.search(str(exc))
    if match:
        raw = match.group(1) or match.group(2)
        if raw is not None:
            try:
                return int(raw)
            except ValueError:
                return None
    errno_val = getattr(exc, "errno", None)
    if isinstance(errno_val, int):
        return errno_val
    return None


def get_scan_trace_path(recovery_id: str, base_dir: Optional[Path] = None) -> Path:
    """Return the canonical case trace path for ``recovery_id``."""
    safe_id = "".join(ch if (ch.isalnum() or ch in ("-", "_")) else "_" for ch in recovery_id)
    root = base_dir if base_dir is not None else (get_worker_scratch_dir_path() / "cases")
    return root / safe_id / "scan_trace.json"


@dataclass
class ScanTrace:
    """Structured per-recovery telemetry trace (never contains file contents)."""

    recovery_id: str
    location_id: str = ""
    location_type: str = ""
    expert_path: Optional[str] = None
    elevated: bool = field(default_factory=is_process_elevated)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    completed_at: Optional[str] = None
    outcome: str = "running"

    open_attempts: List[Dict[str, Any]] = field(default_factory=list)
    partition_table: Optional[Dict[str, Any]] = None
    filesystems_detected: List[Dict[str, Any]] = field(default_factory=list)
    fs_walk: List[Dict[str, Any]] = field(default_factory=list)
    carve_ranges: List[Dict[str, Any]] = field(default_factory=list)
    stages: List[Dict[str, Any]] = field(default_factory=list)
    artifacts_by_source: Dict[str, int] = field(
        default_factory=lambda: {
            "fs_allocated": 0,
            "fs_deleted": 0,
            "fs_orphan": 0,
            "fs_corrupted": 0,
            "recycle_in_bin": 0,
            "recycle_emptied": 0,
            "carved": 0,
            "os_listing": 0,
        }
    )
    fallbacks: List[Dict[str, Any]] = field(default_factory=list)
    filters_and_dedup: Dict[str, Any] = field(
        default_factory=lambda: {
            "total_raw_items": 0,
            "hidden_existing_allocated": 0,
            "matched_existing_duplicates": 0,
            "carve_dedup_links": 0,
            "hidden_only_likely": 0,
            "hidden_category_mismatch": 0,
            "final_visible_items": 0,
        }
    )
    errors: List[str] = field(default_factory=list)

    def record_open_attempt(
        self,
        *,
        path: str,
        access_mode: str = "READ_ONLY",
        result: str,
        windows_error_code: Optional[int] = None,
        error_message: Optional[str] = None,
        geometry: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Append a device/image open attempt with geometry or Win32 error details."""
        entry: Dict[str, Any] = {
            "path": path,
            "access_mode": access_mode,
            "result": result,
            "windows_error_code": windows_error_code,
            "error_message": error_message,
            "geometry": geometry or {},
        }
        self.open_attempts.append(entry)

    def record_stage(
        self,
        *,
        stage: str,
        status: str,
        bytes_scanned: int = 0,
        duration_ms: float = 0.0,
        notes: Optional[str] = None,
    ) -> None:
        """Append or update a stage execution record."""
        self.stages.append(
            {
                "stage": stage,
                "status": status,
                "bytes_scanned": int(bytes_scanned),
                "duration_ms": round(float(duration_ms), 2),
                "notes": notes,
            }
        )

    def record_fallback(
        self,
        *,
        from_step: str,
        to_step: str,
        reason: str,
        allowed: bool = True,
    ) -> None:
        """Record any fallback transition and why it occurred."""
        self.fallbacks.append(
            {
                "from_step": from_step,
                "to_step": to_step,
                "reason": reason,
                "allowed": bool(allowed),
            }
        )

    def increment_source(self, source_key: str, delta: int = 1) -> None:
        """Increment counter in ``artifacts_by_source`` safely."""
        self.artifacts_by_source[source_key] = self.artifacts_by_source.get(source_key, 0) + delta

    def finalize(self, outcome: str) -> None:
        """Mark trace finished with timestamp and terminal outcome."""
        self.outcome = outcome
        self.completed_at = datetime.now(timezone.utc).isoformat()

    def to_dict(self) -> Dict[str, Any]:
        """Serialize trace to a plain JSON-compatible dictionary."""
        return asdict(self)

    def save(self, base_dir: Optional[Path] = None) -> Path:
        """Write ``scan_trace.json`` to the case scratch folder and return the path."""
        target = get_scan_trace_path(self.recovery_id, base_dir=base_dir)
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = target.with_suffix(".json.tmp")
        payload = json.dumps(self.to_dict(), indent=2, sort_keys=True)
        tmp_path.write_text(payload, encoding="utf-8")
        tmp_path.replace(target)
        return target
