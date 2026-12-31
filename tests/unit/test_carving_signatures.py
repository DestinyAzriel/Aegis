"""
Unit tests for the carving format structural validators.
Tests each format with syntactically valid structures, truncated inputs, and corruption.
"""

import struct
import zlib
import pytest

from src.core.carving.formats import (
    validate_jpeg,
    validate_png,
    validate_gif,
    validate_bmp,
    validate_pdf,
    validate_zip,
    validate_isobmff_mp4,
    validate_riff,
    validate_sqlite,
    validate_pe,
    validate_elf,
    validate_ole2,
    validate_7z,
    validate_evtx,
    validate_regf,
)


def test_validate_jpeg_valid():
    """Verify JPEG validation with SOI, DQT, SOF0, SOS, and EOI."""
    data = (
        b"\xFF\xD8"  # SOI
        b"\xFF\xE0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
        b"\xFF\xC0\x00\x0B\x08\x00\x20\x00\x20\x01\x01\x11\x00"  # SOF0 32x32
        b"\xFF\xDA\x00\x08\x01\x01\x00\x00\x3F\x00\xAA\xBB\xCC"  # SOS
        b"\xFF\xD9"  # EOI
    )
    res = validate_jpeg(data)
    assert res.score >= 0.95
    assert res.complete is True
    assert res.truncated is False
    assert res.detected_length == len(data)
    assert res.metadata.get("width") == 32
    assert res.metadata.get("height") == 32


def test_validate_jpeg_truncated():
    """Verify truncated JPEG without EOI is flagged truncated."""
    data = (
        b"\xFF\xD8"
        b"\xFF\xC0\x00\x0B\x08\x00\x20\x00\x20\x01\x01\x11\x00"
        b"\xFF\xDA\x00\x08\x01\x01\x00\x00\x3F\x00\xAA\xBB\xCC"
    )
    res = validate_jpeg(data)
    assert res.complete is False
    assert res.truncated is True


def test_validate_png_valid():
    """Verify PNG chunk walk and CRC verification."""
    # 8-byte magic
    png_bytes = bytearray(b"\x89PNG\r\n\x1a\n")
    # IHDR chunk: 13 bytes data: 64x64, 8-bit, RGB (2), defl (0), filt (0), no interlace (0)
    ihdr_data = struct.pack(">IIBBBBB", 64, 64, 8, 2, 0, 0, 0)
    ihdr_chunk = b"IHDR" + ihdr_data
    ihdr_crc = zlib.crc32(ihdr_chunk) & 0xFFFFFFFF
    png_bytes.extend(struct.pack(">I", 13) + ihdr_chunk + struct.pack(">I", ihdr_crc))

    # IEND chunk
    iend_chunk = b"IEND"
    iend_crc = zlib.crc32(iend_chunk) & 0xFFFFFFFF
    png_bytes.extend(struct.pack(">I", 0) + iend_chunk + struct.pack(">I", iend_crc))

    res = validate_png(bytes(png_bytes))
    assert res.score == 1.0
    assert res.complete is True
    assert res.detected_length == len(png_bytes)
    assert res.metadata.get("width") == 64
    assert res.metadata.get("height") == 64


def test_validate_bmp_valid():
    """Verify BMP BITMAPFILEHEADER and BITMAPINFOHEADER validation."""
    width, height, bpp = 10, 10, 24
    row_stride = ((width * bpp + 31) // 32) * 4  # 32 bytes
    img_size = row_stride * height
    bf_off_bits = 54
    total_size = bf_off_bits + img_size

    hdr = bytearray(b"BM")
    hdr.extend(struct.pack("<IHHI", total_size, 0, 0, bf_off_bits))
    hdr.extend(struct.pack("<IiiHHI", 40, width, height, 1, bpp, 0))
    hdr.extend(b"\x00" * (bf_off_bits - len(hdr)))
    hdr.extend(b"\xFF" * img_size)

    res = validate_bmp(bytes(hdr))
    assert res.score >= 0.90
    assert res.complete is True
    assert res.detected_length == total_size


def test_validate_pdf_valid():
    """Verify PDF with header, objects, startxref, and %%EOF."""
    pdf_bytes = (
        b"%PDF-1.7\n"
        b"1 0 obj<</Type/Catalog>>endobj\n"
        b"xref\n0 2\n0000000000 65535 f \n"
        b"startxref\n30\n%%EOF\n"
    )
    res = validate_pdf(pdf_bytes)
    assert res.score >= 0.95
    assert res.complete is True
    assert res.detected_length == len(pdf_bytes)


def test_validate_sqlite_valid():
    """Verify SQLite 3 header, page size power of 2, and page count."""
    hdr = bytearray(100)
    hdr[:16] = b"SQLite format 3\x00"
    struct.pack_into(">H", hdr, 16, 4096)  # 4KB page size
    hdr[18] = 1  # write version
    hdr[19] = 1  # read version
    struct.pack_into(">I", hdr, 28, 5)     # 5 pages = 20,480 bytes

    res = validate_sqlite(bytes(hdr))
    assert res.score == 1.0
    assert res.complete is True
    assert res.detected_length == 20480


def test_validate_pe_valid():
    """Verify PE DOS header + COFF + sections validation."""
    buf = bytearray(1024)
    buf[:2] = b"MZ"
    e_lfanew = 0x80
    struct.pack_into("<I", buf, 0x3C, e_lfanew)

    # PE signature
    buf[e_lfanew : e_lfanew + 4] = b"PE\x00\x00"
    # COFF: machine=0x8664 (x64), 1 section, opt_size=224
    struct.pack_into("<HHIIIHH", buf, e_lfanew + 4, 0x8664, 1, 0, 0, 0, 224, 0x0002)

    # Section 1 at e_lfanew + 24 + 224 = e_lfanew + 248
    sec_off = e_lfanew + 248
    buf[sec_off : sec_off + 8] = b".text\x00\x00\x00"
    # vsize=512, vaddr=4096, raw_size=512, raw_ptr=1024
    struct.pack_into("<IIII", buf, sec_off + 8, 512, 4096, 512, 1024)

    res = validate_pe(bytes(buf))
    assert res.score >= 0.95
    assert res.complete is True
    assert res.detected_length == 1536  # raw_ptr (1024) + raw_size (512)


def test_validate_7z_valid():
    """Verify 7-Zip header and StartHeader CRC32 validation."""
    hdr = bytearray(32)
    hdr[:6] = b"7z\xBC\xAF\x27\x1C"
    hdr[6] = 0  # major ver
    hdr[7] = 4  # minor ver

    next_hdr_off = 100
    next_hdr_size = 50
    struct.pack_into("<Q", hdr, 12, next_hdr_off)
    struct.pack_into("<Q", hdr, 20, next_hdr_size)
    struct.pack_into("<I", hdr, 28, 0x12345678)  # next header CRC

    # Calculate start header CRC
    start_crc = zlib.crc32(hdr[12:32]) & 0xFFFFFFFF
    struct.pack_into("<I", hdr, 8, start_crc)

    res = validate_7z(bytes(hdr))
    assert res.score == 1.0
    assert res.complete is True
    assert res.detected_length == 32 + 100 + 50
