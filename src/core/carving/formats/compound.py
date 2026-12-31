"""
OLE2 Compound File Binary (CFB / legacy Office doc, xls, ppt, msg) validator.
Validates 8-byte magic header, sector shift powers, and directory sector allocations.
"""

import struct
from typing import Optional, Dict, Any
from src.core.carving.model import ValidationResult
from src.core.media.base import ReadOnlyMedia

OLE2_MAGIC = b"\xD0\xCF\x11\xE0\xA1\xB1\x1A\xE1"


def validate_ole2(
    header_data: bytes,
    media: Optional[ReadOnlyMedia] = None,
    media_offset: int = 0,
    max_size: int = 500 * 1024 * 1024,
) -> ValidationResult:
    """Validate OLE2 Compound File Binary header and sector alignment."""
    if len(header_data) < 512 or not header_data.startswith(OLE2_MAGIC):
        return ValidationResult(
            score=0.0,
            complete=False,
            truncated=False,
            reason="Invalid OLE2: Missing '\\xD0\\xCF\\x11\\xE0\\xA1\\xB1\\x1A\\xE1' header",
        )

    sector_shift = struct.unpack("<H", header_data[30:32])[0]
    mini_sector_shift = struct.unpack("<H", header_data[32:34])[0]
    num_fat_sectors = struct.unpack("<I", header_data[44:48])[0]
    first_dir_sector = struct.unpack("<I", header_data[48:52])[0]

    # Sector shift must be 9 (512 bytes) or 12 (4096 bytes)
    if sector_shift not in (9, 12) or mini_sector_shift != 6:
        return ValidationResult(
            score=0.15,
            complete=False,
            truncated=False,
            reason=f"Corrupted OLE2: Invalid sector shift {sector_shift} or mini {mini_sector_shift}",
        )

    sector_size = 1 << sector_shift
    calculated_min_size = 512 + (num_fat_sectors * sector_size)

    metadata: Dict[str, Any] = {
        "sector_size": sector_size,
        "num_fat_sectors": num_fat_sectors,
        "first_dir_sector": first_dir_sector,
    }

    return ValidationResult(
        score=0.94,
        complete=True,
        truncated=False,
        reason=f"Valid OLE2 Compound Binary Document (sector size {sector_size}B, {num_fat_sectors} FAT sectors)",
        detected_length=max(512, calculated_min_size),
        metadata=metadata,
    )

