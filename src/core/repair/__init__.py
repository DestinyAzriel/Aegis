"""
AegisRecover Repair Framework.

Provides structural repair for corrupted carved artifacts.
Each repairer operates on a copy; source data is NEVER modified.
"""

from src.core.repair.base import (
    Issue,
    IssueSeverity,
    Diagnosis,
    RepairAction,
    RepairStatus,
    RepairResult,
    BaseRepairer,
    REPAIR_MEMORY_CAP_BYTES,
    REPAIR_TIMEOUT_SECONDS,
)
from src.core.repair.manager import RepairManager, RepairMode
from src.core.repair.jpeg_repair import JpegRepairer
from src.core.repair.png_repair import PngRepairer
from src.core.repair.zip_repair import ZipRepairer
from src.core.repair.pdf_repair import PdfRepairer
from src.core.repair.sqlite_repair import SqliteRepairer


def create_default_repair_manager(mode: RepairMode = RepairMode.SUGGEST) -> RepairManager:
    """Instantiate and configure RepairManager with all 5 format repairers."""
    mgr = RepairManager(mode=mode)
    mgr.register_repairer("JPEG", JpegRepairer())
    mgr.register_repairer("PNG", PngRepairer())
    mgr.register_repairer("ZIP", ZipRepairer())
    mgr.register_repairer("PDF", PdfRepairer())
    mgr.register_repairer("SQLITE", SqliteRepairer())
    return mgr


__all__ = [
    "Issue",
    "IssueSeverity",
    "Diagnosis",
    "RepairAction",
    "RepairStatus",
    "RepairResult",
    "BaseRepairer",
    "RepairManager",
    "RepairMode",
    "JpegRepairer",
    "PngRepairer",
    "ZipRepairer",
    "PdfRepairer",
    "SqliteRepairer",
    "create_default_repair_manager",
    "REPAIR_MEMORY_CAP_BYTES",
    "REPAIR_TIMEOUT_SECONDS",
]
