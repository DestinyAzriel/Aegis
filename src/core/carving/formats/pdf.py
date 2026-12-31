"""
PDF structural validator and length resolver.
Validates %PDF- version headers, searches for startxref / xref tables,
and locates the terminal %%EOF trailer.
"""

import re
from typing import Optional, Dict, Any
from src.core.carving.model import ValidationResult
from src.core.media.base import ReadOnlyMedia


def validate_pdf(
    header_data: bytes,
    media: Optional[ReadOnlyMedia] = None,
    media_offset: int = 0,
    max_size: int = 200 * 1024 * 1024,
) -> ValidationResult:
    """Validate PDF document structure and find the terminal %%EOF marker."""
    if len(header_data) < 8 or not header_data.startswith(b"%PDF-"):
        return ValidationResult(
            score=0.0,
            complete=False,
            truncated=False,
            reason="Invalid PDF: Missing '%PDF-' header",
        )

    # Extract version e.g. %PDF-1.4 -> 1.4
    match = re.match(rb"^%PDF-(\d+\.\d+)", header_data)
    version = match.group(1).decode("ascii", errors="ignore") if match else "unknown"

    # Search window for %%EOF trailer incrementally to avoid massive disk I/O
    buf = bytearray(header_data)
    chunk_size = 65536
    last_eof_end = -1
    has_startxref = False

    search_limit = min(max_size, 50 * 1024 * 1024)
    while True:
        # Check if %%EOF is in currently loaded buffer
        idx = buf.rfind(b"%%EOF")
        if idx != -1:
            eof_end = idx + 5
            while eof_end < len(buf) and buf[eof_end] in (b"\r"[0], b"\n"[0], b" "[0]):
                eof_end += 1
            last_eof_end = eof_end
            break

        if not media or len(buf) >= search_limit or (media_offset + len(buf) >= media.size):
            break

        to_read = min(chunk_size, search_limit - len(buf), media.size - (media_offset + len(buf)))
        if to_read <= 0:
            break
        extra = media.read_at(media_offset + len(buf), to_read)
        if not extra:
            break
        buf.extend(extra)
        chunk_size = min(chunk_size * 2, 1024 * 1024)

    if b"startxref" in buf:
        has_startxref = True

    metadata: Dict[str, Any] = {
        "version": version,
        "has_startxref": has_startxref,
        "has_trailer": last_eof_end > 0,
    }

    if last_eof_end > 0 and has_startxref:
        return ValidationResult(
            score=0.98,
            complete=True,
            truncated=False,
            reason=f"Complete PDF v{version} with startxref and verified %%EOF trailer",
            detected_length=last_eof_end,
            metadata=metadata,
        )
    elif last_eof_end > 0:
        return ValidationResult(
            score=0.85,
            complete=True,
            truncated=False,
            reason=f"PDF v{version} with %%EOF trailer (no standard startxref keyword)",
            detected_length=last_eof_end,
            metadata=metadata,
        )
    elif b"obj" in buf:
        return ValidationResult(
            score=0.50,
            complete=False,
            truncated=True,
            reason=f"Truncated PDF v{version}: PDF objects found but missing %%EOF trailer",
            detected_length=len(buf),
            metadata=metadata,
        )
    else:
        return ValidationResult(
            score=0.25,
            complete=False,
            truncated=True,
            reason=f"Incomplete PDF header v{version}",
            detected_length=len(buf),
            metadata=metadata,
        )

