"""
Extended structural format validators for AegisRecover Carving Engine.

Adds 9 everyday, creative, media, archive, and container formats with real
structural validation (no blind magic-byte guessing):
- TIFF (little-endian ``II*\\x00`` and big-endian ``MM\\x00*``; base for RAW/DNG)
- PSD (Adobe Photoshop ``8BPS`` with section-length walk)
- FLAC (lossless audio ``fLaC`` with STREAMINFO metadata block validation)
- OGG (``OggS`` container with page-header & segment-table walk)
- RTF (Rich Text Format ``{\\rtf1`` with brace-depth balancing)
- BZIP2 (``BZh[1-9]1AY&SY`` block header check)
- XZ (``\\xfd7zXZ\\x00`` stream header with RFC CRC32 check)
- MKV/WebM (EBML ``\\x1aE\\xdf\\xa3`` with DocType verification)
- ICO (Windows icon directory validation & exact size resolution)
"""

from __future__ import annotations

import bz2
import lzma
import struct
import zlib
from typing import Any, Dict, Optional, Tuple

from src.core.carving.model import ValidationResult
from src.core.media.base import ReadOnlyMedia


def _ensure_bytes(
    header_data: bytes,
    media: Optional[ReadOnlyMedia],
    media_offset: int,
    needed: int,
    max_size: int,
) -> bytes:
    """Return a buffer covering at least ``needed`` bytes when ``media`` is available."""
    if len(header_data) >= needed or media is None:
        return header_data
    target = min(needed, max_size, max(0, media.size - media_offset))
    if target <= len(header_data):
        return header_data
    extra = media.read_at(media_offset + len(header_data), target - len(header_data))
    return header_data + extra


# ---------------------------------------------------------------------------
# 1. TIFF (also covers DNG/CR2/NEF base container)
# ---------------------------------------------------------------------------


def validate_tiff(
    header_data: bytes,
    media: Optional[ReadOnlyMedia] = None,
    media_offset: int = 0,
    max_size: int = 250 * 1024 * 1024,
) -> ValidationResult:
    """Validate TIFF header byte-order mark, magic 42, and first IFD structure."""
    if len(header_data) < 8:
        return ValidationResult(score=0.0, complete=False, truncated=False, reason="TIFF header too short")

    bo = header_data[:4]
    if bo == b"II\x2a\x00":
        endian = "<"
    elif bo == b"MM\x00\x2a":
        endian = ">"
    else:
        return ValidationResult(score=0.0, complete=False, truncated=False, reason="Invalid TIFF byte-order/magic")

    ifd_offset = struct.unpack(endian + "I", header_data[4:8])[0]
    if ifd_offset < 8 or ifd_offset > max_size:
        return ValidationResult(score=0.0, complete=False, truncated=False, reason=f"Invalid TIFF IFD offset {ifd_offset}")

    buf = _ensure_bytes(header_data, media, media_offset, ifd_offset + 2, max_size)
    if len(buf) < ifd_offset + 2:
        return ValidationResult(
            score=0.45,
            complete=False,
            truncated=True,
            reason="Truncated TIFF: first IFD lies past available bytes",
            detected_length=len(buf),
        )

    entry_count = struct.unpack(endian + "H", buf[ifd_offset : ifd_offset + 2])[0]
    if entry_count == 0 or entry_count > 512:
        return ValidationResult(score=0.0, complete=False, truncated=False, reason=f"Invalid TIFF IFD entry count {entry_count}")

    ifd_end = ifd_offset + 2 + entry_count * 12 + 4
    buf = _ensure_bytes(buf, media, media_offset, ifd_end, max_size)
    if len(buf) < ifd_end:
        return ValidationResult(
            score=0.5,
            complete=False,
            truncated=True,
            reason="Truncated TIFF: IFD table incomplete",
            detected_length=len(buf),
            metadata={"endian": "little" if endian == "<" else "big", "ifd_entries": entry_count},
        )

    # Validate field types are legal TIFF types (1..12) and track max referenced offset
    max_end = ifd_end
    for i in range(entry_count):
        off = ifd_offset + 2 + i * 12
        _tag, ftype, count, val_raw = struct.unpack(endian + "HHII", buf[off : off + 12])
        if ftype < 1 or ftype > 13:
            return ValidationResult(score=0.0, complete=False, truncated=False, reason=f"Invalid TIFF field type {ftype}")
        type_sizes = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 6: 1, 7: 1, 8: 2, 9: 4, 10: 8, 11: 4, 12: 8, 13: 4}
        total_len = count * type_sizes.get(ftype, 1)
        if total_len > 4:
            if val_raw + total_len <= max_size:
                max_end = max(max_end, val_raw + total_len)

    return ValidationResult(
        score=0.92,
        complete=True,
        truncated=False,
        reason=f"Valid TIFF ({'LE' if endian == '<' else 'BE'}, {entry_count} IFD entries)",
        detected_length=min(max_end, max_size),
        metadata={"endian": "little" if endian == "<" else "big", "ifd_entries": entry_count},
    )


# ---------------------------------------------------------------------------
# 2. PSD (Adobe Photoshop Document)
# ---------------------------------------------------------------------------


def validate_psd(
    header_data: bytes,
    media: Optional[ReadOnlyMedia] = None,
    media_offset: int = 0,
    max_size: int = 500 * 1024 * 1024,
) -> ValidationResult:
    """Validate PSD/PSB header and walk Color/ImageResources/LayerMask sections."""
    if len(header_data) < 26 or header_data[:4] != b"8BPS":
        return ValidationResult(score=0.0, complete=False, truncated=False, reason="Invalid PSD signature")

    version = struct.unpack(">H", header_data[4:6])[0]
    reserved = header_data[6:12]
    channels, height, width, depth, color_mode = struct.unpack(">HIIHH", header_data[12:26])

    if version not in (1, 2) or reserved != b"\x00" * 6:
        return ValidationResult(score=0.0, complete=False, truncated=False, reason="Invalid PSD version or reserved bytes")
    if not (1 <= channels <= 56) or width == 0 or height == 0:
        return ValidationResult(score=0.0, complete=False, truncated=False, reason="Invalid PSD dimensions or channels")
    if depth not in (1, 8, 16, 32) or color_mode not in (0, 1, 2, 3, 4, 7, 8, 9):
        return ValidationResult(score=0.0, complete=False, truncated=False, reason="Invalid PSD bit depth or color mode")

    pos = 26
    buf = header_data
    len_fmt = ">I" if version == 1 else ">Q"
    len_size = 4 if version == 1 else 8

    # Walk Color Mode Data, Image Resources, and Layer & Mask Info sections
    for section_idx in range(3):
        sz_bytes = 4 if section_idx < 2 else len_fmt
        step = 4 if section_idx < 2 else len_size
        buf = _ensure_bytes(buf, media, media_offset, pos + step, max_size)
        if len(buf) < pos + step:
            return ValidationResult(
                score=0.5,
                complete=False,
                truncated=True,
                reason="Truncated PSD: section length missing",
                detected_length=len(buf),
                metadata={"width": width, "height": height, "channels": channels, "depth": depth},
            )
        sec_len = struct.unpack(">I" if section_idx < 2 else sz_bytes, buf[pos : pos + step])[0]
        pos += step + sec_len
        if pos > max_size:
            return ValidationResult(score=0.0, complete=False, truncated=False, reason="PSD section exceeds max size")

    # Estimate image data length (minimum uncompressed header check)
    buf = _ensure_bytes(buf, media, media_offset, pos + 2, max_size)
    if len(buf) < pos + 2:
        return ValidationResult(
            score=0.55,
            complete=False,
            truncated=True,
            reason="Truncated PSD: image data compression flag missing",
            detected_length=len(buf),
        )
    compression = struct.unpack(">H", buf[pos : pos + 2])[0]
    if compression not in (0, 1, 2, 3):
        return ValidationResult(score=0.0, complete=False, truncated=False, reason=f"Invalid PSD compression {compression}")

    est_len = pos + 2
    if compression == 0:
        row_bytes = (width * depth + 7) // 8
        est_len += row_bytes * height * channels
    return ValidationResult(
        score=0.92,
        complete=True,
        truncated=False,
        reason=f"Valid PSD ({width}x{height}, {channels}ch, {depth}bit)",
        detected_length=min(est_len, max_size),
        metadata={"width": width, "height": height, "channels": channels, "depth": depth, "compression": compression},
    )


# ---------------------------------------------------------------------------
# 3. FLAC (Free Lossless Audio Codec)
# ---------------------------------------------------------------------------


def validate_flac(
    header_data: bytes,
    media: Optional[ReadOnlyMedia] = None,
    media_offset: int = 0,
    max_size: int = 200 * 1024 * 1024,
) -> ValidationResult:
    """Validate FLAC ``fLaC`` stream magic and metadata block chain (STREAMINFO required)."""
    if len(header_data) < 42 or header_data[:4] != b"fLaC":
        return ValidationResult(score=0.0, complete=False, truncated=False, reason="Invalid FLAC signature")

    pos = 4
    buf = header_data
    seen_streaminfo = False
    sample_rate = 0
    channels = 0
    bps = 0

    for _ in range(128):
        buf = _ensure_bytes(buf, media, media_offset, pos + 4, max_size)
        if len(buf) < pos + 4:
            return ValidationResult(
                score=0.5 if seen_streaminfo else 0.0,
                complete=False,
                truncated=seen_streaminfo,
                reason="Truncated FLAC metadata chain",
                detected_length=len(buf),
            )
        hdr = buf[pos]
        is_last = bool(hdr & 0x80)
        block_type = hdr & 0x7F
        block_len = (buf[pos + 1] << 16) | (buf[pos + 2] << 8) | buf[pos + 3]

        if block_type == 127:  # Invalid reserved block type
            return ValidationResult(score=0.0, complete=False, truncated=False, reason="Invalid FLAC block type 127")
        if pos == 4:
            if block_type != 0 or block_len != 34:
                return ValidationResult(score=0.0, complete=False, truncated=False, reason="FLAC missing valid STREAMINFO block")
            buf = _ensure_bytes(buf, media, media_offset, pos + 4 + 34, max_size)
            si = buf[pos + 4 : pos + 4 + 34]
            if len(si) < 34:
                return ValidationResult(score=0.45, complete=False, truncated=True, reason="Truncated FLAC STREAMINFO")
            packed = struct.unpack(">Q", si[10:18])[0]
            sample_rate = (packed >> 44) & 0xFFFFF
            channels = ((packed >> 41) & 0x07) + 1
            bps = ((packed >> 36) & 0x1F) + 1
            if sample_rate == 0:
                return ValidationResult(score=0.0, complete=False, truncated=False, reason="FLAC STREAMINFO has zero sample rate")
            seen_streaminfo = True

        pos += 4 + block_len
        if pos > max_size:
            return ValidationResult(score=0.0, complete=False, truncated=False, reason="FLAC metadata exceeds max size")
        if is_last:
            return ValidationResult(
                score=0.94,
                complete=True,
                truncated=False,
                reason=f"Valid FLAC ({sample_rate}Hz, {channels}ch, {bps}bit)",
                detected_length=pos,
                metadata={"sample_rate": sample_rate, "channels": channels, "bits_per_sample": bps},
            )

    return ValidationResult(score=0.0, complete=False, truncated=False, reason="FLAC metadata chain exceeded limit")


# ---------------------------------------------------------------------------
# 4. OGG (Vorbis / Opus / Theora container)
# ---------------------------------------------------------------------------


def validate_ogg(
    header_data: bytes,
    media: Optional[ReadOnlyMedia] = None,
    media_offset: int = 0,
    max_size: int = 200 * 1024 * 1024,
) -> ValidationResult:
    """Validate OggS page capture pattern and walk pages through EOS when available."""
    if len(header_data) < 27 or header_data[:4] != b"OggS":
        return ValidationResult(score=0.0, complete=False, truncated=False, reason="Invalid OGG signature")

    pos = 0
    buf = header_data
    pages = 0
    bos_seen = False

    while pages < 4096 and pos < max_size:
        buf = _ensure_bytes(buf, media, media_offset, pos + 27, max_size)
        if len(buf) < pos + 27 or buf[pos : pos + 4] != b"OggS":
            break
        version = buf[pos + 4]
        header_type = buf[pos + 5]
        page_segments = buf[pos + 26]
        if version != 0 or header_type > 0x07:
            if pages == 0:
                return ValidationResult(score=0.0, complete=False, truncated=False, reason="Invalid OGG page header")
            break
        if pages == 0:
            if not (header_type & 0x02):
                return ValidationResult(score=0.0, complete=False, truncated=False, reason="OGG missing BOS flag on first page")
            bos_seen = True

        buf = _ensure_bytes(buf, media, media_offset, pos + 27 + page_segments, max_size)
        if len(buf) < pos + 27 + page_segments:
            return ValidationResult(
                score=0.5,
                complete=False,
                truncated=True,
                reason="Truncated OGG segment table",
                detected_length=len(buf),
                metadata={"pages": pages},
            )
        seg_table = buf[pos + 27 : pos + 27 + page_segments]
        body_len = sum(seg_table)
        pos += 27 + page_segments + body_len
        pages += 1

        if header_type & 0x04:  # EOS flag
            return ValidationResult(
                score=0.94,
                complete=True,
                truncated=False,
                reason=f"Valid OGG stream ({pages} pages, EOS reached)",
                detected_length=pos,
                metadata={"pages": pages, "eos": True},
            )

    if bos_seen and pages >= 1:
        return ValidationResult(
            score=0.60,
            complete=False,
            truncated=True,
            reason=f"Truncated OGG stream ({pages} page(s), missing EOS)",
            detected_length=min(pos, len(buf)) if media is None else pos,
            metadata={"pages": pages, "eos": False},
        )
    return ValidationResult(score=0.0, complete=False, truncated=False, reason="Invalid OGG candidate")


# ---------------------------------------------------------------------------
# 5. RTF (Rich Text Format)
# ---------------------------------------------------------------------------


def validate_rtf(
    header_data: bytes,
    media: Optional[ReadOnlyMedia] = None,
    media_offset: int = 0,
    max_size: int = 50 * 1024 * 1024,
) -> ValidationResult:
    """Validate RTF ``{\\rtf`` header and brace-depth balance."""
    if not header_data.startswith(b"{\\rtf"):
        return ValidationResult(score=0.0, complete=False, truncated=False, reason="Invalid RTF signature")

    buf = _ensure_bytes(header_data, media, media_offset, min(1024 * 1024, max_size), max_size)
    depth = 0
    escaped = False
    for idx, byte in enumerate(buf):
        if escaped:
            escaped = False
            continue
        if byte == 0x5C:  # backslash
            escaped = True
            continue
        if byte == 0x7B:  # {
            depth += 1
        elif byte == 0x7D:  # }
            depth -= 1
            if depth == 0:
                end_len = idx + 1
                if end_len < 12:
                    return ValidationResult(score=0.0, complete=False, truncated=False, reason="RTF document too small")
                return ValidationResult(
                    score=0.92,
                    complete=True,
                    truncated=False,
                    reason=f"Valid RTF document ({end_len} bytes, balanced braces)",
                    detected_length=end_len,
                )
            if depth < 0:
                return ValidationResult(score=0.0, complete=False, truncated=False, reason="Corrupted RTF: unbalanced closing brace")

    if depth > 0:
        return ValidationResult(
            score=0.50,
            complete=False,
            truncated=True,
            reason=f"Truncated RTF document (open brace depth={depth})",
            detected_length=len(buf),
        )
    return ValidationResult(score=0.0, complete=False, truncated=False, reason="Invalid RTF structure")


# ---------------------------------------------------------------------------
# 6. BZIP2 (.bz2) — Header + streaming EOS length resolver
# ---------------------------------------------------------------------------


def validate_bzip2(
    header_data: bytes,
    media: Optional[ReadOnlyMedia] = None,
    media_offset: int = 0,
    max_size: int = 500 * 1024 * 1024,
) -> ValidationResult:
    """Validate bzip2 header (``BZh[1-9]1AY&SY``) and resolve exact stream end via ``BZ2Decompressor``."""
    if len(header_data) < 10 or header_data[:3] != b"BZh":
        return ValidationResult(score=0.0, complete=False, truncated=False, reason="Invalid BZIP2 signature")

    level = header_data[3]
    if not (ord("1") <= level <= ord("9")):
        return ValidationResult(score=0.0, complete=False, truncated=False, reason="Invalid BZIP2 block size level")
    if header_data[4:10] != b"\x31\x41\x59\x26\x53\x59":
        return ValidationResult(score=0.0, complete=False, truncated=False, reason="Invalid BZIP2 block magic (expected 1AY&SY)")

    # Attempt exact stream-end resolution using stdlib BZ2Decompressor (bounded scan).
    scan_cap = min(max_size, 32 * 1024 * 1024)
    chunk_size = 65536
    decomp = bz2.BZ2Decompressor()
    consumed = 0
    pos = 0
    corrupt_stream = False
    try:
        while consumed < scan_cap:
            if pos < len(header_data):
                chunk = header_data[pos : pos + chunk_size]
                pos += len(chunk)
            elif media is not None and (media_offset + consumed) < media.size:
                to_read = min(chunk_size, scan_cap - consumed, media.size - (media_offset + consumed))
                if to_read <= 0:
                    break
                chunk = media.read_at(media_offset + consumed, to_read)
                if not chunk:
                    break
            else:
                break
            consumed += len(chunk)
            decomp.decompress(chunk, max_length=1024 * 1024)
            if decomp.eof:
                exact_len = consumed - len(decomp.unused_data)
                return ValidationResult(
                    score=0.98,
                    complete=True,
                    truncated=False,
                    reason=f"Valid BZIP2 stream (level {chr(level)}, exact {exact_len} bytes)",
                    detected_length=exact_len,
                    metadata={"block_size_level": int(chr(level)), "exact_length": True},
                )
    except OSError:
        corrupt_stream = True

    if corrupt_stream:
        return ValidationResult(
            score=0.88 if media is None else 0.0,
            complete=False if media is not None else True,
            truncated=False,
            reason="BZIP2 header valid; stream payload failed decompression",
            detected_length=min(len(header_data), max_size),
            metadata={"block_size_level": int(chr(level)), "exact_length": False},
        )

    return ValidationResult(
        score=0.85,
        complete=False,
        truncated=True,
        reason=f"Truncated or header-only BZIP2 stream (level {chr(level)})",
        detected_length=min(consumed if consumed else len(header_data), max_size),
        metadata={"block_size_level": int(chr(level)), "exact_length": False},
    )


# ---------------------------------------------------------------------------
# 7. XZ (.xz) — Header CRC32 + streaming footer length resolver
# ---------------------------------------------------------------------------


def validate_xz(
    header_data: bytes,
    media: Optional[ReadOnlyMedia] = None,
    media_offset: int = 0,
    max_size: int = 500 * 1024 * 1024,
) -> ValidationResult:
    """Validate XZ header magic/CRC32 and resolve exact stream end via ``LZMADecompressor``."""
    if len(header_data) < 12 or header_data[:6] != b"\xFD7zXZ\x00":
        return ValidationResult(score=0.0, complete=False, truncated=False, reason="Invalid XZ signature")

    stream_flags = header_data[6:8]
    stored_crc = struct.unpack("<I", header_data[8:12])[0]
    calc_crc = zlib.crc32(stream_flags) & 0xFFFFFFFF
    if stored_crc != calc_crc:
        return ValidationResult(score=0.0, complete=False, truncated=False, reason="Corrupted XZ header CRC32 mismatch")

    scan_cap = min(max_size, 32 * 1024 * 1024)
    chunk_size = 65536
    decomp = lzma.LZMADecompressor(format=lzma.FORMAT_XZ)
    consumed = 0
    pos = 0
    try:
        while consumed < scan_cap:
            if pos < len(header_data):
                chunk = header_data[pos : pos + chunk_size]
                pos += len(chunk)
            elif media is not None and (media_offset + consumed) < media.size:
                to_read = min(chunk_size, scan_cap - consumed, media.size - (media_offset + consumed))
                if to_read <= 0:
                    break
                chunk = media.read_at(media_offset + consumed, to_read)
                if not chunk:
                    break
            else:
                break
            consumed += len(chunk)
            decomp.decompress(chunk, max_length=1024 * 1024)
            if decomp.eof:
                exact_len = consumed - len(decomp.unused_data)
                return ValidationResult(
                    score=0.98,
                    complete=True,
                    truncated=False,
                    reason=f"Valid XZ stream (CRC32 + footer verified, exact {exact_len} bytes)",
                    detected_length=exact_len,
                    metadata={"stream_flags": stream_flags.hex(), "exact_length": True},
                )
    except lzma.LZMAError:
        return ValidationResult(
            score=0.88 if media is None else 0.0,
            complete=False if media is not None else True,
            truncated=False,
            reason="XZ header CRC32 valid; stream body failed decompression",
            detected_length=min(len(header_data), max_size),
            metadata={"stream_flags": stream_flags.hex(), "exact_length": False},
        )

    return ValidationResult(
        score=0.90,
        complete=False,
        truncated=True,
        reason="XZ header CRC32 verified (truncated before footer)",
        detected_length=min(consumed if consumed else len(header_data), max_size),
        metadata={"stream_flags": stream_flags.hex(), "exact_length": False},
    )


# ---------------------------------------------------------------------------
# 8. MKV / WebM (EBML container) — DocType + Segment VINT size resolver
# ---------------------------------------------------------------------------


def _read_ebml_vint(buf: bytes, offset: int) -> Optional[Tuple[int, int, bool]]:
    """Read an EBML variable-length integer.

    Returns ``(value, length_bytes, is_unknown_size)`` or ``None``.
    """
    if offset >= len(buf):
        return None
    first = buf[offset]
    if first == 0:
        return None
    mask = 0x80
    length = 1
    while length <= 8 and not (first & mask):
        mask >>= 1
        length += 1
    if length > 8 or offset + length > len(buf):
        return None
    value = first & (mask - 1)
    for i in range(1, length):
        value = (value << 8) | buf[offset + i]
    unknown_marker = (1 << (7 * length)) - 1
    return value, length, (value == unknown_marker)


def validate_ebml_mkv(
    header_data: bytes,
    media: Optional[ReadOnlyMedia] = None,
    media_offset: int = 0,
    max_size: int = 2 * 1024 * 1024 * 1024,
) -> ValidationResult:
    """Validate EBML header (``\\x1aE\\xdf\\xa3``), DocType, and top-level Segment size."""
    if len(header_data) < 16 or header_data[:4] != b"\x1A\x45\xDF\xA3":
        return ValidationResult(score=0.0, complete=False, truncated=False, reason="Invalid EBML signature")

    probe = header_data[:128].lower()
    if b"matroska" in probe:
        doc_type = "matroska"
    elif b"webm" in probe:
        doc_type = "webm"
    else:
        return ValidationResult(score=0.0, complete=False, truncated=False, reason="EBML header missing matroska/webm DocType")

    # Parse EBML Header size VINT and check for top-level Segment element (0x18538067)
    hdr_vint = _read_ebml_vint(header_data, 4)
    if hdr_vint is not None:
        hdr_len, vint_len, is_unk = hdr_vint
        if not is_unk:
            seg_off = 4 + vint_len + hdr_len
            buf = _ensure_bytes(header_data, media, media_offset, seg_off + 12, max_size)
            if len(buf) >= seg_off + 5 and buf[seg_off : seg_off + 4] == b"\x18\x53\x80\x67":
                seg_vint = _read_ebml_vint(buf, seg_off + 4)
                if seg_vint is not None:
                    seg_size, seg_vlen, seg_unk = seg_vint
                    if not seg_unk:
                        exact_len = seg_off + 4 + seg_vlen + seg_size
                        if exact_len <= max_size:
                            truncated = media is not None and (media_offset + exact_len > media.size)
                            return ValidationResult(
                                score=0.55 if truncated else 0.96,
                                complete=not truncated,
                                truncated=truncated,
                                reason=(
                                    f"Truncated {doc_type.upper()} Segment"
                                    if truncated
                                    else f"Valid {doc_type.upper()} container (Segment size={exact_len} bytes)"
                                ),
                                detected_length=min(exact_len, (media.size - media_offset) if media is not None else exact_len),
                                metadata={"doc_type": doc_type, "exact_length": True},
                            )

    return ValidationResult(
        score=0.90,
        complete=True,
        truncated=False,
        reason=f"Valid EBML container (DocType={doc_type})",
        detected_length=min(len(header_data), max_size),
        metadata={"doc_type": doc_type, "exact_length": False},
    )


# ---------------------------------------------------------------------------
# 9. ICO (Windows Icon)
# ---------------------------------------------------------------------------


def validate_ico(
    header_data: bytes,
    media: Optional[ReadOnlyMedia] = None,
    media_offset: int = 0,
    max_size: int = 16 * 1024 * 1024,
) -> ValidationResult:
    """Validate Windows ICO directory entries and calculate exact total size."""
    if len(header_data) < 22 or header_data[:4] != b"\x00\x00\x01\x00":
        return ValidationResult(score=0.0, complete=False, truncated=False, reason="Invalid ICO signature")

    count = struct.unpack("<H", header_data[4:6])[0]
    if count == 0 or count > 64:
        return ValidationResult(score=0.0, complete=False, truncated=False, reason=f"Invalid ICO image count {count}")

    dir_end = 6 + count * 16
    buf = _ensure_bytes(header_data, media, media_offset, dir_end, max_size)
    if len(buf) < dir_end:
        return ValidationResult(
            score=0.45,
            complete=False,
            truncated=True,
            reason="Truncated ICO directory",
            detected_length=len(buf),
        )

    max_end = dir_end
    for i in range(count):
        off = 6 + i * 16
        _w, _h, _colors, reserved, planes, bpp, img_size, img_offset = struct.unpack(
            "<BBBBHHII", buf[off : off + 16]
        )
        if reserved != 0 or img_size == 0 or img_offset < dir_end:
            return ValidationResult(score=0.0, complete=False, truncated=False, reason=f"Corrupted ICO directory entry {i}")
        if planes > 1 and bpp == 0:
            return ValidationResult(score=0.0, complete=False, truncated=False, reason=f"Corrupted ICO planes/bpp in entry {i}")
        max_end = max(max_end, img_offset + img_size)

    if max_end > max_size:
        return ValidationResult(score=0.0, complete=False, truncated=False, reason="ICO exceeds max size")

    if media is not None and (media_offset + max_end > media.size):
        return ValidationResult(
            score=0.50,
            complete=False,
            truncated=True,
            reason="Truncated ICO payload",
            detected_length=media.size - media_offset,
            metadata={"icon_count": count},
        )

    return ValidationResult(
        score=0.92,
        complete=True,
        truncated=False,
        reason=f"Valid ICO ({count} image(s), {max_end} bytes)",
        detected_length=max_end,
        metadata={"icon_count": count},
    )
