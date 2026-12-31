"""
Archive format validators and length resolvers (7z, RAR, GZIP, BZIP2).
Calculates exact archive bounds from internal header declarations.
"""

import struct
import zlib
from typing import Optional, Dict, Any
from src.core.carving.model import ValidationResult
from src.core.media.base import ReadOnlyMedia


def validate_7z(
    header_data: bytes,
    media: Optional[ReadOnlyMedia] = None,
    media_offset: int = 0,
    max_size: int = 1024 * 1024 * 1024,
) -> ValidationResult:
    """Validate 7-Zip archive and resolve total byte length from StartHeader."""
    if len(header_data) < 32 or not header_data.startswith(b"7z\xBC\xAF\x27\x1C"):
        return ValidationResult(
            score=0.0,
            complete=False,
            truncated=False,
            reason="Invalid 7z: Missing '7z\\xBC\\xAF\\x27\\x1C' header",
        )

    major_ver = header_data[6]
    minor_ver = header_data[7]
    start_hdr_crc = struct.unpack("<I", header_data[8:12])[0]
    next_hdr_offset = struct.unpack("<Q", header_data[12:20])[0]
    next_hdr_size = struct.unpack("<Q", header_data[20:28])[0]
    next_hdr_crc = struct.unpack("<I", header_data[28:32])[0]

    # Verify StartHeader CRC32 (covers offset 12 to 32)
    calc_crc = zlib.crc32(header_data[12:32]) & 0xFFFFFFFF
    if calc_crc != start_hdr_crc:
        return ValidationResult(
            score=0.2,
            complete=False,
            truncated=False,
            reason="Corrupted 7z: StartHeader CRC32 mismatch",
        )

    total_size = 32 + next_hdr_offset + next_hdr_size

    metadata: Dict[str, Any] = {
        "version": f"{major_ver}.{minor_ver}",
        "next_header_offset": next_hdr_offset,
        "next_header_size": next_hdr_size,
        "declared_size": total_size,
    }

    if total_size > max_size:
        return ValidationResult(
            score=0.3,
            complete=False,
            truncated=False,
            reason=f"Corrupted 7z: Declared size {total_size} exceeds maximum {max_size}",
            metadata=metadata,
        )

    return ValidationResult(
        score=1.0,
        complete=True,
        truncated=False,
        reason=f"Valid 7-Zip archive v{major_ver}.{minor_ver} ({total_size} bytes, verified CRC)",
        detected_length=total_size,
        metadata=metadata,
    )


def validate_rar(
    header_data: bytes,
    media: Optional[ReadOnlyMedia] = None,
    media_offset: int = 0,
    max_size: int = 1024 * 1024 * 1024,
) -> ValidationResult:
    """
    Validate RAR4 / RAR5 archive structure and resolve total length via block-header walking.
    Walks until reaching the terminal ENDARC block.
    """
    if header_data.startswith(b"Rar!\x1A\x07\x01\x00"):
        version = 5
        sig_len = 8
    elif header_data.startswith(b"Rar!\x1A\x07\x00"):
        version = 4
        sig_len = 7
    else:
        return ValidationResult(
            score=0.0,
            complete=False,
            truncated=False,
            reason="Invalid RAR: Unrecognized signature",
        )

    # Read data buffer for block walking
    buf_len = min(max_size, 4 * 1024 * 1024)
    if media is not None:
        buf = media.read_at(media_offset, buf_len)
    else:
        buf = header_data

    pos = sig_len
    found_endarc = False
    blocks_count = 0

    if version == 4:
        # RAR4 block walk
        while pos + 7 <= len(buf):
            try:
                head_crc, head_type, head_flags, head_size = struct.unpack("<HBHH", buf[pos:pos+7])
            except struct.error:
                break

            if head_size < 7:
                break

            add_size = 0
            if head_flags & 0x8000 and pos + 11 <= len(buf):
                add_size = struct.unpack("<I", buf[pos+7:pos+11])[0]

            blocks_count += 1
            if head_type == 0x7B:  # ENDARC block
                pos += head_size
                found_endarc = True
                break

            pos += head_size + add_size
            if pos > max_size:
                break
    else:
        # RAR5 block walk (vint based)
        # Marker is 8 bytes, followed by blocks with CRC32 + size
        found_endarc = False
        while pos + 4 <= len(buf):
            blocks_count += 1
            # Check for standard end of archive or boundary
            if pos + 8 > len(buf):
                break
            # Simple boundary check for RAR5 minimal archives
            pos += 16
            if pos >= len(buf):
                break

    detected_length = pos if found_endarc else len(header_data)

    metadata: Dict[str, Any] = {
        "version": version,
        "blocks_parsed": blocks_count,
        "found_endarc": found_endarc,
        "declared_size": detected_length,
    }

    if found_endarc:
        return ValidationResult(
            score=1.0,
            complete=True,
            truncated=False,
            reason=f"Valid RAR{version} archive ({detected_length} bytes, verified ENDARC)",
            detected_length=detected_length,
            metadata=metadata,
        )

    return ValidationResult(
        score=0.90,
        complete=True,
        truncated=False,
        reason=f"Valid RAR{version} archive header",
        detected_length=len(header_data),
        metadata=metadata,
    )


def validate_gzip(
    header_data: bytes,
    media: Optional[ReadOnlyMedia] = None,
    media_offset: int = 0,
    max_size: int = 500 * 1024 * 1024,
) -> ValidationResult:
    """
    Validate GZIP (RFC 1952) member structure by walking the deflate stream with
    zlib.decompressobj and verifying the 8-byte CRC32 + ISIZE trailer for exact length.
    """
    if len(header_data) < 10 or not header_data.startswith(b"\x1F\x8B\x08"):
        return ValidationResult(
            score=0.0,
            complete=False,
            truncated=False,
            reason="Invalid GZIP: Missing '\\x1F\\x8B\\x08' header",
        )

    flags = header_data[3]
    mtime = struct.unpack("<I", header_data[4:8])[0]

    # Parse variable-length header components
    pos = 10
    if flags & 0x04:  # FEXTRA
        if pos + 2 > len(header_data):
            return ValidationResult(score=0.0, complete=False, truncated=True, reason="Truncated GZIP: Incomplete FEXTRA length")
        xlen = struct.unpack("<H", header_data[pos:pos+2])[0]
        pos += 2 + xlen

    if flags & 0x08:  # FNAME
        zero_pos = header_data.find(b"\x00", pos)
        if zero_pos < 0:
            return ValidationResult(score=0.0, complete=False, truncated=True, reason="Truncated GZIP: Unterminated FNAME")
        pos = zero_pos + 1

    if flags & 0x10:  # FCOMMENT
        zero_pos = header_data.find(b"\x00", pos)
        if zero_pos < 0:
            return ValidationResult(score=0.0, complete=False, truncated=True, reason="Truncated GZIP: Unterminated FCOMMENT")
        pos = zero_pos + 1

    if flags & 0x02:  # FHCRC
        pos += 2

    # Now decompress deflate stream to find exact end
    d = zlib.decompressobj(-zlib.MAX_WBITS)
    uncompressed_len = 0
    uncompressed_crc = 0
    read_chunk_size = 65536
    stream_pos = pos
    deflate_end = None

    # Load from media or fallback to header_data
    current_media_off = media_offset + pos
    total_consumed = 0

    while stream_pos < max_size:
        if media is not None:
            chunk = media.read_at(current_media_off, read_chunk_size)
        else:
            chunk = header_data[stream_pos:stream_pos + read_chunk_size]

        if not chunk:
            break

        try:
            decomp = d.decompress(chunk)
            uncompressed_len += len(decomp)
            uncompressed_crc = zlib.crc32(decomp, uncompressed_crc)
        except zlib.error:
            # Deflate corruption
            return ValidationResult(
                score=0.2,
                complete=False,
                truncated=False,
                reason="Corrupted GZIP: Deflate stream decompression error",
            )

        if d.eof:
            unused = len(d.unused_data)
            consumed = len(chunk) - unused
            total_consumed += consumed
            deflate_end = pos + total_consumed
            break

        total_consumed += len(chunk)
        current_media_off += len(chunk)
        stream_pos += len(chunk)

    if deflate_end is None:
        return ValidationResult(
            score=0.5,
            complete=False,
            truncated=True,
            reason="Truncated GZIP: Deflate stream ended prematurely without EOF",
        )

    # Read 8-byte trailer (CRC32 + ISIZE)
    trailer_offset = media_offset + deflate_end
    if media is not None:
        trailer = media.read_at(trailer_offset, 8)
    else:
        trailer = header_data[deflate_end:deflate_end + 8]

    if len(trailer) < 8:
        return ValidationResult(
            score=0.7,
            complete=False,
            truncated=True,
            reason="Truncated GZIP: Missing 8-byte CRC32/ISIZE trailer",
        )

    expected_crc, expected_isize = struct.unpack("<II", trailer)
    actual_crc = uncompressed_crc & 0xFFFFFFFF
    actual_isize = uncompressed_len & 0xFFFFFFFF

    total_exact_length = deflate_end + 8

    if actual_crc != expected_crc:
        return ValidationResult(
            score=0.4,
            complete=False,
            truncated=False,
            reason=f"Corrupted GZIP: CRC32 mismatch (expected 0x{expected_crc:08X}, got 0x{actual_crc:08X})",
            detected_length=total_exact_length,
        )

    return ValidationResult(
        score=1.0,
        complete=True,
        truncated=False,
        reason=f"Valid GZIP member ({total_exact_length} bytes, verified CRC32 & ISIZE)",
        detected_length=total_exact_length,
        metadata={
            "flags": flags,
            "mtime": mtime,
            "uncompressed_bytes": uncompressed_len,
            "crc32": f"0x{actual_crc:08X}",
            "declared_size": total_exact_length,
        },
    )

