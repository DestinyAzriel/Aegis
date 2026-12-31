"""
BMP structural validator and length resolver.
Validates BITMAPFILEHEADER and BITMAPINFOHEADER consistency,
calculates stride and expected file size, and handles ambiguous short header checks.
"""

import struct
from typing import Optional, Dict, Any
from src.core.carving.model import ValidationResult
from src.core.media.base import ReadOnlyMedia


def validate_bmp(
    header_data: bytes,
    media: Optional[ReadOnlyMedia] = None,
    media_offset: int = 0,
    max_size: int = 100 * 1024 * 1024,
) -> ValidationResult:
    """Validate BMP file structure and verify internal size declarations."""
    if len(header_data) < 54 or header_data[:2] != b"BM":
        return ValidationResult(
            score=0.0,
            complete=False,
            truncated=False,
            reason="Invalid BMP: Missing 'BM' signature or header too short",
        )

    bf_size, reserved1, reserved2, bf_off_bits = struct.unpack("<IHHI", header_data[2:14])
    bi_size = struct.unpack("<I", header_data[14:18])[0]

    # Stricter checks because 'BM' is a short 2-byte header (ambiguous)
    if reserved1 != 0 or reserved2 != 0:
        return ValidationResult(
            score=0.1,
            complete=False,
            truncated=False,
            reason="Corrupted BMP candidate: Non-zero reserved fields",
        )

    # Valid DIB header sizes: 40 (INFO), 108 (V4), 124 (V5), 12 (CORE)
    if bi_size not in (12, 40, 52, 56, 108, 124):
        return ValidationResult(
            score=0.1,
            complete=False,
            truncated=False,
            reason=f"Corrupted BMP candidate: Unrecognized DIB header size {bi_size}",
        )

    if bi_size >= 40:
        bi_width, bi_height, bi_planes, bi_bit_count, bi_compression = struct.unpack(
            "<iiHHI", header_data[18:34]
        )
    else:  # OS/2 1.x CORE header (12 bytes)
        bi_width, bi_height, bi_planes, bi_bit_count = struct.unpack(
            "<hhhh", header_data[18:26]
        )
        bi_compression = 0

    if bi_planes != 1 or bi_width <= 0 or bi_height == 0:
        return ValidationResult(
            score=0.15,
            complete=False,
            truncated=False,
            reason=f"Corrupted BMP geometry: planes={bi_planes}, width={bi_width}, height={bi_height}",
        )

    if bi_bit_count not in (1, 4, 8, 16, 24, 32):
        return ValidationResult(
            score=0.2,
            complete=False,
            truncated=False,
            reason=f"Corrupted BMP bit count: {bi_bit_count} bpp",
        )

    row_stride = ((bi_width * bi_bit_count + 31) // 32) * 4
    expected_image_size = row_stride * abs(bi_height)
    calculated_total_size = bf_off_bits + expected_image_size

    # bf_size in header is often exact; sometimes 0 in uncompressed bitmaps
    final_length = bf_size if (bf_size > bf_off_bits and bf_size <= max_size) else calculated_total_size

    metadata: Dict[str, Any] = {
        "width": bi_width,
        "height": abs(bi_height),
        "bit_count": bi_bit_count,
        "compression": bi_compression,
        "row_stride": row_stride,
        "declared_size": bf_size,
    }

    # Verify if media is present that we don't exceed media bounds
    if media and (media_offset + final_length > media.size):
        return ValidationResult(
            score=0.45,
            complete=False,
            truncated=True,
            reason=f"Truncated BMP ({bi_width}x{abs(bi_height)}): calculated size {final_length} exceeds media bounds",
            detected_length=media.size - media_offset,
            metadata=metadata,
        )

    return ValidationResult(
        score=0.92,
        complete=True,
        truncated=False,
        reason=f"Valid BMP ({bi_width}x{abs(bi_height)} @ {bi_bit_count}bpp, {final_length} bytes)",
        detected_length=final_length,
        metadata=metadata,
    )

