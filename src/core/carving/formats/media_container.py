"""
Media container validators and length resolvers.
Supports ISO BMFF (MP4, MOV, M4A) atom/box walking and RIFF (WAV, AVI, WEBP) chunk verification.
"""

import struct
from typing import Optional, Dict, Any
from src.core.carving.model import ValidationResult
from src.core.media.base import ReadOnlyMedia


def validate_isobmff_mp4(
    header_data: bytes,
    media: Optional[ReadOnlyMedia] = None,
    media_offset: int = 0,
    max_size: int = 2 * 1024 * 1024 * 1024,
) -> ValidationResult:
    """Validate MP4/MOV/M4A ISO Base Media File Format by walking top-level atoms/boxes."""
    if len(header_data) < 8:
        return ValidationResult(score=0.0, complete=False, truncated=False, reason="Header too short")

    # Magic can be ftyp at offset 4 or directly at 0
    buf = bytearray(header_data)
    pos = 0

    has_ftyp = False
    has_moov = False
    has_mdat = False
    major_brand = ""
    boxes_seen = 0
    chunk_size = 65536

    while pos < len(buf) or (media and len(buf) < max_size):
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

        box_size = struct.unpack(">I", buf[pos : pos + 4])[0]
        box_type = bytes(buf[pos + 4 : pos + 8])

        if not all((32 <= b <= 126) for b in box_type):
            break

        actual_box_len = box_size
        if box_size == 1:  # 64-bit largesize
            if pos + 16 > len(buf):
                if media and len(buf) < max_size:
                    extra = media.read_at(media_offset + len(buf), 16)
                    buf.extend(extra)
                else:
                    break
            if pos + 16 > len(buf):
                break
            actual_box_len = struct.unpack(">Q", buf[pos + 8 : pos + 16])[0]
        elif box_size == 0:  # Extends to EOF
            actual_box_len = len(buf) - pos

        if actual_box_len < 8:
            break

        boxes_seen += 1

        if box_type == b"ftyp":
            has_ftyp = True
            if pos + 12 <= len(buf):
                major_brand = buf[pos + 8 : pos + 12].decode("ascii", errors="ignore").strip()
        elif box_type == b"moov":
            has_moov = True
        elif box_type == b"mdat":
            has_mdat = True

        pos += actual_box_len
        if pos >= max_size:
            break

    metadata: Dict[str, Any] = {
        "major_brand": major_brand,
        "boxes_seen": boxes_seen,
        "has_ftyp": has_ftyp,
        "has_moov": has_moov,
        "has_mdat": has_mdat,
    }

    if has_ftyp and (has_moov or has_mdat):
        return ValidationResult(
            score=0.96,
            complete=has_moov and has_mdat,
            truncated=not (has_moov and has_mdat),
            reason=f"Valid MP4 container (brand='{major_brand}', boxes={boxes_seen})",
            detected_length=pos if (has_moov and has_mdat) else None,
            metadata=metadata,
        )
    else:
        return ValidationResult(
            score=0.25,
            complete=False,
            truncated=True,
            reason="Corrupted MP4 container: Missing required ftyp/moov/mdat boxes",
            metadata=metadata,
        )


def validate_riff(
    header_data: bytes,
    media: Optional[ReadOnlyMedia] = None,
    media_offset: int = 0,
    max_size: int = 1024 * 1024 * 1024,
) -> ValidationResult:
    """Validate RIFF container (WAV, AVI, WEBP) and resolve exact payload size."""
    if len(header_data) < 12 or not header_data.startswith(b"RIFF"):
        return ValidationResult(
            score=0.0,
            complete=False,
            truncated=False,
            reason="Invalid RIFF: Missing 'RIFF' header",
        )

    riff_size = struct.unpack("<I", header_data[4:8])[0]
    total_file_size = riff_size + 8
    format_fourcc = header_data[8:12]

    format_name = "RIFF"
    if format_fourcc == b"WAVE":
        format_name = "WAV"
    elif format_fourcc == b"AVI ":
        format_name = "AVI"
    elif format_fourcc == b"WEBP":
        format_name = "WEBP"

    metadata: Dict[str, Any] = {
        "format": format_name,
        "fourcc": format_fourcc.decode("ascii", errors="ignore"),
        "declared_size": total_file_size,
    }

    if total_file_size < 12 or total_file_size > max_size:
        return ValidationResult(
            score=0.2,
            complete=False,
            truncated=False,
            reason=f"Corrupted RIFF: Invalid declared size {total_file_size}",
            metadata=metadata,
        )

    if media and (media_offset + total_file_size > media.size):
        return ValidationResult(
            score=0.5,
            complete=False,
            truncated=True,
            reason=f"Truncated {format_name}: Declared size {total_file_size} exceeds media bounds",
            detected_length=media.size - media_offset,
            metadata=metadata,
        )

    return ValidationResult(
        score=0.95,
        complete=True,
        truncated=False,
        reason=f"Valid {format_name} container ({total_file_size} bytes)",
        detected_length=total_file_size,
        metadata=metadata,
    )

