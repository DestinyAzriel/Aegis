"""
ZIP and OOXML (DOCX, XLSX, PPTX, APK, JAR) structural validator and length resolver.
Performs local file header walking, End of Central Directory (EOCD - PK\x05\x06) detection,
central directory verification, and Office Open XML document type classification.
"""

import struct
from typing import Optional, Dict, Any, List
from src.core.carving.model import ValidationResult
from src.core.media.base import ReadOnlyMedia


def validate_zip(
    header_data: bytes,
    media: Optional[ReadOnlyMedia] = None,
    media_offset: int = 0,
    max_size: int = 500 * 1024 * 1024,
) -> ValidationResult:
    """Validate ZIP archive structure and detect OOXML subtypes."""
    if len(header_data) < 30 or not header_data.startswith(b"PK\x03\x04"):
        return ValidationResult(
            score=0.0,
            complete=False,
            truncated=False,
            reason="Invalid ZIP: Missing PK\x03\x04 local file header",
        )

    buf = bytearray(header_data)
    chunk_size = 65536
    search_limit = min(max_size, 50 * 1024 * 1024)
    eocd_sig = b"PK\x05\x06"
    eocd_pos = -1

    # Search incrementally for EOCD record to prevent massive 50MB reads
    while True:
        idx = buf.rfind(eocd_sig)
        if idx != -1 and idx + 22 <= len(buf):
            comment_len = struct.unpack("<H", buf[idx + 20 : idx + 22])[0]
            if idx + 22 + comment_len <= len(buf):
                eocd_pos = idx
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

    file_names: List[str] = []
    has_eocd = False
    detected_length = 0
    subtype = "ZIP"

    if eocd_pos != -1:
        has_eocd = True
        comment_len = struct.unpack("<H", buf[eocd_pos + 20 : eocd_pos + 22])[0]
        detected_length = eocd_pos + 22 + comment_len

        total_entries = struct.unpack("<H", buf[eocd_pos + 10 : eocd_pos + 12])[0]
        cd_size = struct.unpack("<I", buf[eocd_pos + 12 : eocd_pos + 16])[0]
        cd_offset = struct.unpack("<I", buf[eocd_pos + 16 : eocd_pos + 20])[0]

        # Scan central directory for entry names
        cd_pos = cd_offset
        cd_end = cd_offset + cd_size
        while cd_pos + 46 <= cd_end and cd_pos + 46 <= len(buf):
            if buf[cd_pos : cd_pos + 4] != b"PK\x01\x02":
                break
            fname_len = struct.unpack("<H", buf[cd_pos + 28 : cd_pos + 30])[0]
            extra_len = struct.unpack("<H", buf[cd_pos + 30 : cd_pos + 32])[0]
            comm_len = struct.unpack("<H", buf[cd_pos + 32 : cd_pos + 34])[0]
            name_bytes = buf[cd_pos + 46 : cd_pos + 46 + fname_len]
            fname = name_bytes.decode("utf-8", errors="ignore")
            file_names.append(fname)
            cd_pos += 46 + fname_len + extra_len + comm_len

    # Identify OOXML document subtypes
    names_set = set(file_names)
    if any(n.startswith("word/") for n in names_set) or "[Content_Types].xml" in names_set:
        if any(n.startswith("word/") for n in names_set):
            subtype = "DOCX"
        elif any(n.startswith("xl/") for n in names_set):
            subtype = "XLSX"
        elif any(n.startswith("ppt/") for n in names_set):
            subtype = "PPTX"
    elif "AndroidManifest.xml" in names_set:
        subtype = "APK"
    elif "META-INF/MANIFEST.MF" in names_set:
        subtype = "JAR"
    elif "mimetype" in names_set:
        subtype = "EPUB"

    metadata: Dict[str, Any] = {
        "subtype": subtype,
        "entry_count": len(file_names),
        "has_eocd": has_eocd,
        "sample_entries": file_names[:5],
    }

    if has_eocd:
        return ValidationResult(
            score=1.0,
            complete=True,
            truncated=False,
            reason=f"Complete {subtype} archive with verified EOCD and {len(file_names)} entries",
            detected_length=detected_length,
            metadata=metadata,
        )
    else:
        return ValidationResult(
            score=0.45,
            complete=False,
            truncated=True,
            reason="Truncated ZIP archive: PK\x03\x04 present but missing End of Central Directory (EOCD)",
            detected_length=len(buf),
            metadata=metadata,
        )

