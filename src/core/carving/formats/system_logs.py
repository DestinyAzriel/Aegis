"""
Forensic system log validators (Windows EVTX Event Log and REGF Registry Hive).
Validates mathematical header checksums (CRC32 for EVTX, XOR32 for REGF).
"""

import struct
import zlib
from typing import Optional, Dict, Any
from src.core.carving.model import ValidationResult
from src.core.media.base import ReadOnlyMedia


def validate_evtx(
    header_data: bytes,
    media: Optional[ReadOnlyMedia] = None,
    media_offset: int = 0,
    max_size: int = 1024 * 1024 * 1024,
) -> ValidationResult:
    """Validate Windows EVTX event log header and verify 120-byte CRC32."""
    if len(header_data) < 128 or not header_data.startswith(b"ElfFile\x00"):
        return ValidationResult(
            score=0.0,
            complete=False,
            truncated=False,
            reason="Invalid EVTX: Missing 'ElfFile\\0' header",
        )

    header_size = struct.unpack("<H", header_data[32:34])[0]
    num_chunks = struct.unpack("<H", header_data[36:38])[0]
    expected_crc = struct.unpack("<I", header_data[124:128])[0]

    calc_crc = zlib.crc32(header_data[:120]) & 0xFFFFFFFF
    is_crc_valid = (calc_crc == expected_crc)

    total_size = 4096 + (num_chunks * 65536) if (header_size == 4096 and num_chunks > 0) else 4096

    metadata: Dict[str, Any] = {
        "num_chunks": num_chunks,
        "is_crc_valid": is_crc_valid,
        "calculated_size": total_size,
    }

    if is_crc_valid:
        return ValidationResult(
            score=1.0,
            complete=True,
            truncated=False,
            reason=f"Valid Windows EVTX Event Log ({num_chunks} chunks, verified CRC32)",
            detected_length=total_size,
            metadata=metadata,
        )
    else:
        return ValidationResult(
            score=0.35,
            complete=False,
            truncated=False,
            reason="Corrupted EVTX: Header CRC32 checksum mismatch",
            detected_length=total_size,
            metadata=metadata,
        )


def validate_regf(
    header_data: bytes,
    media: Optional[ReadOnlyMedia] = None,
    media_offset: int = 0,
    max_size: int = 500 * 1024 * 1024,
) -> ValidationResult:
    """Validate Windows REGF registry hive header and compute 32-bit XOR checksum."""
    if len(header_data) < 512 or not header_data.startswith(b"regf"):
        return ValidationResult(
            score=0.0,
            complete=False,
            truncated=False,
            reason="Invalid REGF: Missing 'regf' header",
        )

    expected_xor = struct.unpack("<I", header_data[508:512])[0]
    # Compute XOR32 over first 508 bytes (127 32-bit words)
    calc_xor = 0
    for i in range(0, 508, 4):
        val = struct.unpack("<I", header_data[i : i + 4])[0]
        calc_xor ^= val

    is_xor_valid = (calc_xor == expected_xor)
    hive_length = struct.unpack("<I", header_data[40:44])[0]
    total_size = 4096 + hive_length if hive_length > 0 else 4096

    metadata: Dict[str, Any] = {
        "hive_length": hive_length,
        "is_checksum_valid": is_xor_valid,
        "calculated_size": total_size,
    }

    if is_xor_valid:
        return ValidationResult(
            score=1.0,
            complete=True,
            truncated=False,
            reason=f"Valid Windows REGF Registry Hive ({total_size} bytes, verified XOR checksum)",
            detected_length=total_size,
            metadata=metadata,
        )
    else:
        return ValidationResult(
            score=0.35,
            complete=False,
            truncated=False,
            reason="Corrupted REGF: Header XOR32 checksum mismatch",
            detected_length=total_size,
            metadata=metadata,
        )

