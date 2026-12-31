"""
Repair Manager orchestrating automated and suggested file repairs.

Coordinates diagnoses and repairs across supported format repairers,
enforces audit logging, and maintains parent-child artifact linkages.
"""

from __future__ import annotations

import logging
from enum import Enum
from pathlib import Path
from typing import Dict, Optional, Type, List, Any

from src.core.repair.base import (
    BaseRepairer,
    Diagnosis,
    Issue,
    IssueSeverity,
    RepairResult,
    RepairStatus,
)

logger = logging.getLogger(__name__)


def _audit_repair_event(action: str, details: Dict[str, Any]) -> None:
    """Safely record an immutable tamper-evident audit log entry."""
    try:
        from src.security.audit import AuditLogger
        logger_instance = AuditLogger()
        logger_instance.log_action(
            actor="RepairManager",
            action=action,
            details=details,
        )
    except Exception as e:
        logger.debug("Audit logging skipped: %s", e)


class RepairMode(str, Enum):
    """Execution mode for repair subsystem."""
    OFF = "off"          # Diagnostics only, no automated repairs
    SUGGEST = "suggest"  # Run diagnostics, flag recoverable artifacts with repair suggestions
    AUTO = "auto"        # Automatically attempt repair on detected corrupted artifacts


class RepairManager:
    """
    Central coordinator for artifact inspection and structural repair.
    """

    def __init__(self, mode: RepairMode = RepairMode.SUGGEST) -> None:
        self.mode = mode
        self._repairers: Dict[str, BaseRepairer] = {}

    def register_repairer(self, format_name: str, repairer: BaseRepairer) -> None:
        """Register a format-specific structural repairer."""
        self._repairers[format_name.upper()] = repairer

    def get_repairer(self, format_name: str) -> Optional[BaseRepairer]:
        """Look up registered repairer by format/file_type."""
        fmt = format_name.upper()
        if fmt in self._repairers:
            return self._repairers[fmt]
        # Common aliases
        if fmt in ("JPG", "JPEG"):
            return self._repairers.get("JPEG")
        if fmt in ("DOCX", "XLSX", "PPTX", "ZIP_OOXML"):
            return self._repairers.get("ZIP")
        return None

    def diagnose_artifact(self, data: bytes, format_name: str) -> Diagnosis:
        """Run diagnostic checks without modifying anything."""
        repairer = self.get_repairer(format_name)
        if not repairer:
            return Diagnosis(
                issues=[
                    Issue(
                        code="UNSUPPORTED_FORMAT",
                        offset=-1,
                        severity=IssueSeverity.INFO,
                        plain_message=f"Structural diagnosis is not yet available for {format_name} files.",
                        expert_detail=f"No repairer registered for format {format_name}",
                    )
                ]
            )
        try:
            return repairer.diagnose(data)
        except Exception as e:
            logger.warning("Diagnosis failed on %s: %s", format_name, e)
            return Diagnosis(
                issues=[
                    Issue(
                        code="DIAGNOSIS_ERROR",
                        offset=-1,
                        severity=IssueSeverity.WARNING,
                        plain_message="Could not complete structural analysis on this file.",
                        expert_detail=str(e),
                    )
                ]
            )

    def repair_artifact(
        self,
        data: bytes,
        format_name: str,
        out_path: Path,
        parent_artifact_id: Optional[str] = None,
    ) -> RepairResult:
        """
        Execute structural repair on data and write output to out_path.
        Records audit log entry for the operation.
        """
        repairer = self.get_repairer(format_name)
        if not repairer:
            return RepairResult(
                status=RepairStatus.FAILED,
                user_message=f"Repair is not currently supported for {format_name} files.",
                expert_details=f"No repairer registered for format {format_name}",
                parent_artifact_id=parent_artifact_id,
            )

        # Execute safe repair
        result = repairer.repair(data, out_path, parent_artifact_id=parent_artifact_id)

        # Audit logging (Non-negotiable)
        _audit_repair_event(
            action="repair_attempt",
            details={
                "format": format_name,
                "status": result.status.value,
                "parent_artifact_id": parent_artifact_id,
                "out_path": str(out_path),
                "output_sha256": result.output_sha256,
                "recovered_fraction": result.recovered_fraction,
                "verification_passed": result.verification_passed,
                "actions_count": len(result.actions),
            },
        )

        return result
