"""
PNG structural validator and length resolver.
Performs RFC 2083 chunk walking, IHDR geometry verification,
per-chunk CRC32 integrity validation, and IEND trailer resolution.
"""

import struct
import zlib
from typing import Optional, Dict, Any
from src.core.carving.model import ValidationResult
from src.core.media.base import ReadOnlyMedia

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def validate_png(
    header_data: bytes,
    media: Optional[ReadOnlyMedia] = None,
    media_offset: int = 0,
    max_size: int = 100 * 1024 * 1024,
) -> ValidationResult:
    """Validate PNG file by walking chunks and verifying CRC32 checksums."""
    if len(header_data) < 8 or header_data[:8] != PNG_MAGIC:
        return ValidationResult(
            score=0.0,
            complete=False,
            truncated=False,
            reason="Invalid PNG: Missing 8-byte PNG signature",
        )

    buf = bytearray(header_data)
    pos = 8
    width = 0
    height = 0
    has_ihdr = False
    has_iend = False
    chunks_seen = 0
    crc_errors = 0
    chunk_size = 65536

    while pos < len(buf) or (media and len(buf) < max_size):
        # We need at least 8 bytes for length (4) + chunk_type (4)
        if pos + 8 > len(buf):
            if media and len(buf) < max_size:
                to_read = min(chunk_size, max_size - len(buf))
                extra = media.read_at(media_offset + len(buf), to_read)
                if not extra:
                    break
                buf.extend(extra)
            else:
                break

        if pos + 8 > len(buf):
            break

        data_len = struct.unpack(">I", buf[pos : pos + 4])[0]
        chunk_type = bytes(buf[pos + 4 : pos + 8])

        # Validate chunk_type ASCII letters
        if not all((65 <= b <= 90) or (97 <= b <= 122) for b in chunk_type):
            break

        total_chunk_len = 12 + data_len  # 4 len + 4 type + data + 4 crc
        if pos + total_chunk_len > len(buf):
            if media and len(buf) < max_size:
                needed = (pos + total_chunk_len) - len(buf)
                to_read = min(max(needed, chunk_size), max_size - len(buf))
                extra = media.read_at(media_offset + len(buf), to_read)
                if not extra:
                    break
                buf.extend(extra)
            else:
                break

        if pos + total_chunk_len > len(buf):
            break

        # Verify CRC32
        chunk_payload = buf[pos + 4 : pos + 8 + data_len]
        expected_crc = struct.unpack(">I", buf[pos + 8 + data_len : pos + total_chunk_len])[0]
        calc_crc = zlib.crc32(chunk_payload) & 0xFFFFFFFF
        if calc_crc != expected_crc:
            crc_errors += 1

        chunks_seen += 1

        if chunk_type == b"IHDR" and data_len >= 13:
            has_ihdr = True
            width, height = struct.unpack(">II", chunk_payload[4:12])

        if chunk_type == b"IEND":
            has_iend = True
            pos += total_chunk_len
            break

        pos += total_chunk_len

    metadata: Dict[str, Any] = {
        "width": width,
        "height": height,
        "chunks_seen": chunks_seen,
        "crc_errors": crc_errors,
    }

    if has_ihdr and has_iend and crc_errors == 0:
        return ValidationResult(
            score=1.0,
            complete=True,
            truncated=False,
            reason=f"Complete PNG ({width}x{height}) with {chunks_seen} verified CRC chunks",
            detected_length=pos,
            metadata=metadata,
        )
    elif has_ihdr and has_iend:
        score = max(0.6, 1.0 - (crc_errors * 0.1))
        return ValidationResult(
            score=score,
            complete=True,
            truncated=False,
            reason=f"PNG with IEND trailer but {crc_errors} chunk CRC mismatches",
            detected_length=pos,
            metadata=metadata,
        )
    elif has_ihdr:
        return ValidationResult(
            score=0.5,
            complete=False,
            truncated=True,
            reason=f"Truncated PNG: IHDR ({width}x{height}) present but missing IEND",
            detected_length=pos,
            metadata=metadata,
        )
    else:
        return ValidationResult(
            score=0.2,
            complete=False,
            truncated=True,
            reason="Corrupted PNG: Missing valid IHDR header",
            detected_length=pos,
            metadata=metadata,
        )

