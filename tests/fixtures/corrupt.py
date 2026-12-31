"""
Deterministic corruption mutator library for testing forensic file repair.

Provides standard corruption operations to simulate real-world data loss:
truncation, sector zeroing, bit flips, CRC corruption, structure stripping,
and leading noise insertion.
"""

from __future__ import annotations

import re
from typing import List, Optional


def truncate_at_ratio(data: bytes, ratio: float = 0.8) -> bytes:
    """Truncate data to a specific percentage (e.g. 0.80 = 80% remaining)."""
    if ratio <= 0.0:
        return b""
    cutoff = max(1, int(len(data) * ratio))
    return data[:cutoff]


def zero_byte_range(data: bytes, start: int, length: int) -> bytes:
    """Zero out a specific range of bytes (simulating unallocated or bad sectors)."""
    buf = bytearray(data)
    end = min(len(buf), start + length)
    for i in range(max(0, start), end):
        buf[i] = 0
    return bytes(buf)


def flip_bytes(data: bytes, offsets: List[int]) -> bytes:
    """Invert (XOR 0xFF) bytes at specified offsets."""
    buf = bytearray(data)
    for off in offsets:
        if 0 <= off < len(buf):
            buf[off] ^= 0xFF
    return bytes(buf)


def prepend_garbage(data: bytes, n: int = 64, fill_byte: int = 0xAA) -> bytes:
    """Prepend non-file garbage bytes (simulating misaligned carving offsets)."""
    return bytes([fill_byte] * n) + data


def corrupt_header_bytes(data: bytes, n: int = 4) -> bytes:
    """Corrupt the first n bytes of the file."""
    if len(data) < n:
        return bytes([0x00] * len(data))
    return bytes([0x00] * n) + data[n:]


def strip_jpeg_eoi(data: bytes) -> bytes:
    """Remove trailing 0xFFD9 marker from JPEG."""
    if data.endswith(b"\xFF\xD9"):
        return data[:-2]
    eoi_idx = data.rfind(b"\xFF\xD9")
    if eoi_idx > 0:
        return data[:eoi_idx]
    return data


def strip_jpeg_dht(data: bytes) -> bytes:
    """Remove DHT (Define Huffman Table) markers from JPEG."""
    pos = 0
    buf = bytearray()
    while pos < len(data):
        idx = data.find(b"\xFF\xC4", pos)
        if idx < 0:
            buf.extend(data[pos:])
            break
        buf.extend(data[pos:idx])
        # Skip the DHT segment
        if idx + 4 <= len(data):
            seg_len = (data[idx + 2] << 8) | data[idx + 3]
            pos = idx + 2 + seg_len
        else:
            pos = len(data)
    return bytes(buf)


def corrupt_png_crc(data: bytes) -> bytes:
    """Corrupt the CRC of the IHDR chunk in a PNG."""
    buf = bytearray(data)
    ihdr_idx = buf.find(b"IHDR")
    if ihdr_idx > 0 and ihdr_idx + 4 + 13 + 4 <= len(buf):
        # CRC is 13 data bytes after IHDR
        crc_pos = ihdr_idx + 4 + 13
        buf[crc_pos] ^= 0x55
        buf[crc_pos + 1] ^= 0xAA
    return bytes(buf)


def strip_png_iend(data: bytes) -> bytes:
    """Strip trailing IEND chunk from PNG."""
    iend_idx = data.rfind(b"IEND")
    if iend_idx >= 4:
        return data[:iend_idx - 4]  # Cut off length field as well
    return data


def strip_central_directory(data: bytes) -> bytes:
    """Strip Central Directory and EOCD from ZIP file (simulate incomplete file)."""
    cd_sig = b"PK\x01\x02"
    eocd_sig = b"PK\x05\x06"
    idx = data.find(cd_sig)
    if idx > 0:
        return data[:idx]
    idx_eocd = data.find(eocd_sig)
    if idx_eocd > 0:
        return data[:idx_eocd]
    return data[:int(len(data) * 0.7)]


def strip_pdf_xref(data: bytes) -> bytes:
    """Remove xref table, startxref, and trailer from PDF."""
    xref_idx = data.rfind(b"xref")
    if xref_idx > 0:
        return data[:xref_idx]
    return data[:int(len(data) * 0.8)]


def corrupt_sqlite_page_size(data: bytes) -> bytes:
    """Corrupt SQLite header page size field at offset 16..18."""
    buf = bytearray(data)
    if len(buf) >= 18:
        buf[16] = 0x12
        buf[17] = 0x34
    return bytes(buf)

