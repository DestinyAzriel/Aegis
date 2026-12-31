"""
JPEG structural validator and length resolver.
Performs ITU-T T.81 marker sequence walking, SOF dimension parsing,
entropy stream byte-stuffing traversal, and EOI (0xFFD9) trailer resolution.
"""

import struct
from typing import Optional, Tuple
from src.core.carving.model import ValidationResult
from src.core.media.base import ReadOnlyMedia


def validate_jpeg(
    header_data: bytes,
    media: Optional[ReadOnlyMedia] = None,
    media_offset: int = 0,
    max_size: int = 50 * 1024 * 1024,
) -> ValidationResult:
    """
    Validate a JPEG file stream by walking markers from SOI (0xFFD8) to EOI (0xFFD9).
    """
    if len(header_data) < 4 or header_data[:2] != b"\xFF\xD8":
        return ValidationResult(
            score=0.0,
            complete=False,
            truncated=False,
            reason="Invalid JPEG: Missing SOI header (0xFFD8)",
        )

    pos = 2
    sof_found = False
    width = 0
    height = 0
    has_eoi = False
    detected_length = 0

    # If media provided, we can read chunks as needed up to max_size
    buf = bytearray(header_data)
    chunk_size = 65536

    while pos < len(buf) or (media and len(buf) < max_size):
        if pos + 2 > len(buf):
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

        if buf[pos] != 0xFF:
            # Possible corruption or scan desync
            break

        marker = buf[pos + 1]

        # Standalone markers with no payload
        if marker in (0xD8, 0xD9, 0x01) or (0xD0 <= marker <= 0xD7):
            if marker == 0xD9:  # EOI
                has_eoi = True
                detected_length = pos + 2
                break
            pos += 2
            continue

        # Markers with 2-byte payload length
        if pos + 4 > len(buf):
            if media and len(buf) < max_size:
                to_read = min(chunk_size, max_size - len(buf))
                extra = media.read_at(media_offset + len(buf), to_read)
                if not extra:
                    break
                buf.extend(extra)
            else:
                break

        if pos + 4 > len(buf):
            break

        payload_len = struct.unpack(">H", buf[pos + 2 : pos + 4])[0]
        if payload_len < 2:
            return ValidationResult(
                score=0.1,
                complete=False,
                truncated=True,
                reason="Corrupted JPEG: Invalid marker payload length < 2",
            )

        # Baseline / Progressive DCT (SOF0, SOF1, SOF2)
        if marker in (0xC0, 0xC1, 0xC2):
            sof_found = True
            if pos + 9 <= len(buf):
                height = struct.unpack(">H", buf[pos + 5 : pos + 7])[0]
                width = struct.unpack(">H", buf[pos + 7 : pos + 9])[0]

        # Start of Scan (SOS - 0xDA): payload followed immediately by entropy stream
        if marker == 0xDA:
            pos += 2 + payload_len
            # Walk entropy-coded stream until EOI (0xFFD9)
            # In entropy data, 0xFF is stuffed as 0xFF00, restart markers are 0xFFD0-0xFFD7.
            while True:
                if pos + 2 > len(buf):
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

                if buf[pos] == 0xFF:
                    next_b = buf[pos + 1] if pos + 1 < len(buf) else 0x00
                    if next_b == 0x00:
                        # Stuffed byte: skip 0xFF00
                        pos += 2
                        continue
                    elif 0xD0 <= next_b <= 0xD7:
                        # Restart marker: skip 0xFFDn
                        pos += 2
                        continue
                    elif next_b == 0xD9:
                        # EOI found!
                        has_eoi = True
                        detected_length = pos + 2
                        break
                    elif next_b != 0xFF:
                        # Other non-restart marker ends entropy scan
                        break
                pos += 1
            break

        pos += 2 + payload_len

    metadata = {"width": width, "height": height, "sof_found": sof_found}

    if has_eoi and sof_found:
        return ValidationResult(
            score=0.98,
            complete=True,
            truncated=False,
            reason=f"Complete JPEG ({width}x{height}) with valid markers and EOI trailer",
            detected_length=detected_length,
            metadata=metadata,
        )
    elif has_eoi:
        return ValidationResult(
            score=0.80,
            complete=True,
            truncated=False,
            reason="JPEG with EOI trailer but missing/unparsed SOF",
            detected_length=detected_length,
            metadata=metadata,
        )
    elif sof_found:
        return ValidationResult(
            score=0.55,
            complete=False,
            truncated=True,
            reason=f"Truncated JPEG: SOF ({width}x{height}) present but missing EOI trailer",
            detected_length=len(buf) if len(buf) > 0 else None,
            metadata=metadata,
        )
    else:
        return ValidationResult(
            score=0.30,
            complete=False,
            truncated=True,
            reason="Incomplete JPEG header: Missing SOF and EOI",
            detected_length=len(buf) if len(buf) > 0 else None,
            metadata=metadata,
        )

