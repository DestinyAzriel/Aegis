"""
Media factory: open_media() auto-detects format and returns the correct ReadOnlyMedia.

This is the SINGLE authorised entry point for opening any source media.
Every call is logged to the audit trail as a MEDIA_OPENED event.
"""

import logging
import os
from typing import Optional

from src.core.media.base import ReadOnlyMedia
from src.core.media.errors import MediaError, NotSupportedYet
from src.core.media.image import RawImageMedia
from src.core.media.segmented import SegmentedRawMedia
from src.core.media.ewf import EWFMedia
from src.core.media.vmdk import VMDKMedia

logger = logging.getLogger("aegis.media")

# Extensions handled by RawImageMedia
_RAW_EXTENSIONS = frozenset({".dd", ".raw", ".img", ".bin", ".iso"})
# Extensions handled by EWFMedia (stub)
_EWF_EXTENSIONS = frozenset({".e01", ".ex01", ".l01", ".lx01"})
# Extensions handled by VMDKMedia (stub)
_VMDK_EXTENSIONS = frozenset({".vmdk"})
# Segmented raw pattern suffix lengths (3+ digit numeric extension)
_SEGMENTED_MIN_DIGITS = 3


def _is_segmented(path: str) -> bool:
    """Return True if path looks like a split-raw segment (.001, .002, ...)."""
    import re
    return bool(re.search(r"\.\d{3,}$", path))


def _is_physical_device(path: str) -> bool:
    """Return True for Windows physical drive or raw volume paths (e.g. \\\\.\\PhysicalDrive0, \\\\.\\C:)."""
    import re
    norm = path.replace("/", "\\").lower()
    if norm.startswith("\\\\.\\physicaldrive") or norm.startswith("\\\\.\\disk"):
        return True
    return bool(re.match(r"^\\\\\.\\[a-z]:$", norm))


def open_media(
    path_or_id: str,
    options: Optional[dict] = None,
) -> ReadOnlyMedia:
    """
    Auto-detect media format and return the appropriate ReadOnlyMedia.

    Detection order:
    1. Windows physical drive path  → PhysicalDriveMedia
    2. Segmented raw (.001/.002/…)  → SegmentedRawMedia
    3. EWF (.e01/.ex01/…)          → EWFMedia (raises NotSupportedYet)
    4. VMDK (.vmdk)                → VMDKMedia (raises NotSupportedYet)
    5. Raw image (.dd/.img/…)      → RawImageMedia
    6. Unknown extension           → RawImageMedia (best-effort)

    Args:
        path_or_id: Filesystem path, Windows physical drive path, or device ID.
        options: Optional dict with keys:
            sector_size (int): Override logical sector size (default: 512).
            physical_sector_size (int): Override physical sector size (default: 512).

    Returns:
        ReadOnlyMedia instance — always read-only. Caller must close() or use as context manager.

    Raises:
        MediaError subclass on failure.
    """
    opts = options or {}
    sector_size: int = int(opts.get("sector_size", 512))
    physical_sector_size: int = int(opts.get("physical_sector_size", sector_size))

    ext = os.path.splitext(path_or_id)[1].lower()

    # Determine media class
    if _is_physical_device(path_or_id):
        # Import here to avoid loading Win32 symbols on non-Windows for tests
        from src.core.media.physical import PhysicalDriveMedia
        media: ReadOnlyMedia = PhysicalDriveMedia(path_or_id)
    elif _is_segmented(path_or_id):
        media = SegmentedRawMedia(path_or_id, sector_size, physical_sector_size)
    elif ext in _EWF_EXTENSIONS:
        media = EWFMedia(path_or_id)  # always raises NotSupportedYet
    elif ext in _VMDK_EXTENSIONS:
        media = VMDKMedia(path_or_id)  # always raises NotSupportedYet
    else:
        # Raw image (known or unknown extension — best effort)
        media = RawImageMedia(path_or_id, sector_size, physical_sector_size)

    logger.info(
        "MEDIA_OPENED path=%s type=%s size=%s",
        path_or_id,
        type(media).__name__,
        getattr(media, "size", "unknown"),
    )
    return media

