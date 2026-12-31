"""
SQLite database structural validator and length resolver.
Validates SQLite 3 database header fields, page size power-of-2 constraints,
and resolves database file size from page counts.
"""

import struct
from typing import Optional, Dict, Any
from src.core.carving.model import ValidationResult
from src.core.media.base import ReadOnlyMedia

SQLITE_MAGIC = b"SQLite format 3\x00"


def validate_sqlite(
    header_data: bytes,
    media: Optional[ReadOnlyMedia] = None,
    media_offset: int = 0,
    max_size: int = 10 * 1024 * 1024 * 1024,
) -> ValidationResult:
    """Validate SQLite format 3 database header and compute exact file size."""
    if len(header_data) < 100 or not header_data.startswith(SQLITE_MAGIC):
        return ValidationResult(
            score=0.0,
            complete=False,
            truncated=False,
            reason="Invalid SQLite: Missing 'SQLite format 3\\0' header",
        )

    raw_page_size = struct.unpack(">H", header_data[16:18])[0]
    page_size = 65536 if raw_page_size == 1 else raw_page_size

    # Validate page size is power of 2 between 512 and 65536
    if page_size < 512 or page_size > 65536 or (page_size & (page_size - 1)) != 0:
        return ValidationResult(
            score=0.2,
            complete=False,
            truncated=False,
            reason=f"Corrupted SQLite: Invalid page size {page_size}",
        )

    write_version = header_data[18]
    read_version = header_data[19]
    reserved_space = header_data[20]
    page_count = struct.unpack(">I", header_data[28:32])[0]
    freelist_count = struct.unpack(">I", header_data[36:40])[0]

    # Valid write/read versions are 1 (legacy) and 2 (WAL mode)
    if write_version not in (1, 2) or read_version not in (1, 2):
        return ValidationResult(
            score=0.25,
            complete=False,
            truncated=False,
            reason=f"Corrupted SQLite: Unsupported version ({write_version}/{read_version})",
        )

    calculated_size = page_count * page_size if page_count > 0 else page_size

    metadata: Dict[str, Any] = {
        "page_size": page_size,
        "page_count": page_count,
        "freelist_count": freelist_count,
        "wal_mode": (write_version == 2),
        "calculated_size": calculated_size,
    }

    if calculated_size > max_size:
        return ValidationResult(
            score=0.3,
            complete=False,
            truncated=False,
            reason=f"Corrupted SQLite: Absurd calculated size ({calculated_size} bytes)",
            metadata=metadata,
        )

    if media and (media_offset + calculated_size > media.size):
        return ValidationResult(
            score=0.55,
            complete=False,
            truncated=True,
            reason=f"Truncated SQLite database: Declared {page_count} pages exceeds media bounds",
            detected_length=media.size - media_offset,
            metadata=metadata,
        )

    return ValidationResult(
        score=1.0,
        complete=True,
        truncated=False,
        reason=f"Valid SQLite 3 database ({page_count} pages of {page_size}B = {calculated_size} bytes)",
        detected_length=calculated_size,
        metadata=metadata,
    )

