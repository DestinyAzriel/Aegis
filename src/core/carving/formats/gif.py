"""
GIF structural validator and length resolver.
Performs GIF87a/GIF89a block traversal, sub-block walking, and 0x3B trailer resolution.
"""

import struct
from typing import Optional, Dict, Any
from src.core.carving.model import ValidationResult
from src.core.media.base import ReadOnlyMedia


def validate_gif(
    header_data: bytes,
    media: Optional[ReadOnlyMedia] = None,
    media_offset: int = 0,
    max_size: int = 50 * 1024 * 1024,
) -> ValidationResult:
    """Validate GIF file structure and determine exact byte length."""
    if len(header_data) < 13 or (header_data[:6] not in (b"GIF87a", b"GIF89a")):
        return ValidationResult(
            score=0.0,
            complete=False,
            truncated=False,
            reason="Invalid GIF: Header is not GIF87a or GIF89a",
        )

    buf = bytearray(header_data)
    chunk_size = 65536
    width, height = struct.unpack("<HH", buf[6:10])
    packed = buf[10]

    pos = 13
    # Global Color Table
    if packed & 0x80:
        gct_size = 3 * (1 << ((packed & 0x07) + 1))
        pos += gct_size

    has_trailer = False
    images_found = 0

    while pos < len(buf) or (media and len(buf) < max_size):
        if pos >= len(buf):
            if media and len(buf) < max_size:
                to_read = min(chunk_size, max_size - len(buf))
                extra = media.read_at(media_offset + len(buf), to_read)
                if not extra:
                    break
                buf.extend(extra)
            else:
                break

        if pos >= len(buf):
            break

        intro = buf[pos]
        if intro == 0x3B:  # Trailer
            has_trailer = True
            pos += 1
            break

        elif intro == 0x21:  # Extension block
            if pos + 2 > len(buf):
                break
            pos += 2  # Skip 0x21 and label
            # Walk data sub-blocks
            while True:
                if pos >= len(buf):
                    if media and len(buf) < max_size:
                        extra = media.read_at(media_offset + len(buf), chunk_size)
                        if not extra:
                            break
                        buf.extend(extra)
                    else:
                        break
                if pos >= len(buf):
                    break
                block_len = buf[pos]
                pos += 1
                if block_len == 0:
                    break
                pos += block_len

        elif intro == 0x2C:  # Image Descriptor
            if pos + 10 > len(buf):
                break
            images_found += 1
            img_packed = buf[pos + 9]
            pos += 10
            # Local color table
            if img_packed & 0x80:
                lct_size = 3 * (1 << ((img_packed & 0x07) + 1))
                pos += lct_size
            if pos >= len(buf):
                break
            pos += 1  # LZW minimum code size
            # Walk raster data sub-blocks
            while True:
                if pos >= len(buf):
                    if media and len(buf) < max_size:
                        extra = media.read_at(media_offset + len(buf), chunk_size)
                        if not extra:
                            break
                        buf.extend(extra)
                    else:
                        break
                if pos >= len(buf):
                    break
                sub_len = buf[pos]
                pos += 1
                if sub_len == 0:
                    break
                pos += sub_len
        else:
            # Unknown block or corruption
            break

    metadata = {"width": width, "height": height, "images_found": images_found}

    if has_trailer:
        return ValidationResult(
            score=0.98,
            complete=True,
            truncated=False,
            reason=f"Complete GIF ({width}x{height}) with {images_found} frame(s) and 0x3B trailer",
            detected_length=pos,
            metadata=metadata,
        )
    elif images_found > 0:
        return ValidationResult(
            score=0.6,
            complete=False,
            truncated=True,
            reason=f"Truncated GIF: {images_found} frame(s) found but missing 0x3B trailer",
            detected_length=pos,
            metadata=metadata,
        )
    else:
        return ValidationResult(
            score=0.3,
            complete=False,
            truncated=True,
            reason="Incomplete GIF: Header present but no frames or trailer found",
            detected_length=pos,
            metadata=metadata,
        )

