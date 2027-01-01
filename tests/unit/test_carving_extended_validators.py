"""Unit tests for the 9 extended structural format carving validators.

Each format tests valid, truncated/incomplete, corrupted-field, and decoy cases,
plus registration in ``SIGNATURE_REGISTRY``.
"""

from __future__ import annotations

import struct
import zlib

from src.core.carving.formats import (
    validate_bzip2,
    validate_ebml_mkv,
    validate_flac,
    validate_ico,
    validate_ogg,
    validate_psd,
    validate_rtf,
    validate_tiff,
    validate_xz,
)
from src.core.carving.signatures import get_signature_by_name


def test_extended_signatures_registered():
    for name in ("TIFF_LE", "TIFF_BE", "PSD", "ICO", "FLAC", "OGG", "MKV_WEBM", "RTF", "BZIP2", "XZ"):
        sig = get_signature_by_name(name)
        assert sig is not None, f"Missing signature registration: {name}"
        assert sig.validator is not None


def _build_minimal_tiff(endian: str = "<", entry_count: int = 2) -> bytes:
    magic = b"II\x2a\x00" if endian == "<" else b"MM\x00\x2a"
    buf = bytearray(magic)
    buf.extend(struct.pack(endian + "I", 8))  # IFD0 at offset 8
    buf.extend(struct.pack(endian + "H", entry_count))
    for i in range(entry_count):
        # tag, type=LONG(4), count=1, value=64
        buf.extend(struct.pack(endian + "HHII", 0x0100 + i, 4, 1, 64))
    buf.extend(struct.pack(endian + "I", 0))  # next IFD = 0
    return bytes(buf)


def test_validate_tiff():
    le = _build_minimal_tiff("<")
    be = _build_minimal_tiff(">")
    assert validate_tiff(le).score >= 0.85
    assert validate_tiff(be).score >= 0.85
    assert validate_tiff(le[:12]).truncated is True
    bad_count = bytearray(le)
    struct.pack_into("<H", bad_count, 8, 0)
    assert validate_tiff(bytes(bad_count)).score == 0.0
    assert validate_tiff(b"II\x2a\x00\x00\x00\x00\x00decoy").score == 0.0


def _build_minimal_psd() -> bytes:
    header = b"8BPS" + struct.pack(">H", 1) + (b"\x00" * 6) + struct.pack(">HIIHH", 3, 4, 4, 8, 3)
    sections = struct.pack(">III", 0, 0, 0)  # color, resources, layer mask
    img_data = struct.pack(">H", 0) + (b"\x80" * (4 * 4 * 3))  # raw uncompressed
    return header + sections + img_data


def test_validate_psd():
    valid = _build_minimal_psd()
    res = validate_psd(valid)
    assert res.score >= 0.85 and res.complete and res.detected_length == len(valid)
    assert validate_psd(valid[:30]).truncated is True
    bad = bytearray(valid)
    bad[5] = 9  # invalid version
    assert validate_psd(bytes(bad)).score == 0.0
    assert validate_psd(b"8BPS" + b"X" * 40).score == 0.0


def _build_minimal_flac() -> bytes:
    si = bytearray(34)
    # sample_rate=44100 (20 bits), channels=2 (value 1, 3 bits), bps=16 (value 15, 5 bits)
    packed = (44100 << 44) | (1 << 41) | (15 << 36)
    struct.pack_into(">Q", si, 10, packed)
    # 0x80 = last metadata block, type 0 = STREAMINFO, length 34
    hdr = bytes([0x80, 0x00, 0x00, 34])
    return b"fLaC" + hdr + bytes(si) + b"\x00" * 16


def test_validate_flac():
    valid = _build_minimal_flac()
    res = validate_flac(valid)
    assert res.score >= 0.85 and res.complete and res.detected_length == 42
    assert validate_flac(valid[:16]).score == 0.0
    bad_sr = bytearray(valid)
    bad_sr[18:26] = b"\x00" * 8
    assert validate_flac(bytes(bad_sr)).score == 0.0
    assert validate_flac(b"fLaC" + b"\xFF" * 50).score == 0.0


def _build_minimal_ogg() -> bytes:
    # Single BOS+EOS page (header_type=0x06), 1 segment of 8 bytes
    hdr = b"OggS" + bytes([0, 0x06]) + (b"\x00" * 20) + bytes([1, 8])
    return hdr + b"OpusHead"


def test_validate_ogg():
    valid = _build_minimal_ogg()
    res = validate_ogg(valid)
    assert res.score >= 0.85 and res.complete and res.detected_length == len(valid)
    # Missing EOS (BOS only = 0x02) -> truncated
    no_eos = bytearray(valid)
    no_eos[5] = 0x02
    assert validate_ogg(bytes(no_eos)).truncated is True
    # Missing BOS on page 0 -> rejected
    no_bos = bytearray(valid)
    no_bos[5] = 0x00
    assert validate_ogg(bytes(no_bos)).score == 0.0
    assert validate_ogg(b"OggS" + b"\xFF" * 40).score == 0.0


def test_validate_rtf():
    valid = b"{\\rtf1\\ansi Hello {\\b world}!}"
    res = validate_rtf(valid)
    assert res.score >= 0.85 and res.complete and res.detected_length == len(valid)
    assert validate_rtf(b"{\\rtf1\\ansi Hello unclosed").truncated is True
    assert validate_rtf(b"{\\rtf1}bad").score == 0.0
    assert validate_rtf(b"not an rtf file").score == 0.0


def test_validate_bzip2():
    valid = b"BZh9\x31\x41\x59\x26\x53\x59" + b"\x00" * 16
    assert validate_bzip2(valid).score >= 0.85
    assert validate_bzip2(b"BZh0\x31\x41\x59\x26\x53\x59").score == 0.0
    assert validate_bzip2(b"BZh9NOTBLOCK").score == 0.0
    assert validate_bzip2(b"BZh9").score == 0.0


def test_validate_xz():
    flags = b"\x00\x01"
    crc = struct.pack("<I", zlib.crc32(flags) & 0xFFFFFFFF)
    valid = b"\xFD7zXZ\x00" + flags + crc + b"\x00" * 8
    assert validate_xz(valid).score >= 0.85
    bad_crc = b"\xFD7zXZ\x00" + flags + b"\xDE\xAD\xBE\xEF"
    assert validate_xz(bad_crc).score == 0.0
    assert validate_xz(b"\xFD7zXZ\x00").score == 0.0
    assert validate_xz(b"decoy bytes").score == 0.0


def test_validate_ebml_mkv():
    mkv = b"\x1A\x45\xDF\xA3" + b"\x9F\x42\x86\x81\x01\x42\x82\x88matroska" + b"\x00" * 16
    webm = b"\x1A\x45\xDF\xA3" + b"\x9F\x42\x86\x81\x01\x42\x82\x84webm" + b"\x00" * 16
    assert validate_ebml_mkv(mkv).score >= 0.85
    assert validate_ebml_mkv(webm).score >= 0.85
    assert validate_ebml_mkv(b"\x1A\x45\xDF\xA3" + b"\x00" * 32).score == 0.0
    assert validate_ebml_mkv(b"decoy").score == 0.0


def test_validate_ico():
    header = b"\x00\x00\x01\x00" + struct.pack("<H", 1)
    entry = struct.pack("<BBBBHHII", 16, 16, 0, 0, 1, 32, 40, 22)
    payload = b"\x28" + b"\x00" * 39
    valid = header + entry + payload
    res = validate_ico(valid)
    assert res.score >= 0.85 and res.complete and res.detected_length == len(valid)
    bad = bytearray(valid)
    bad[9] = 1  # non-zero reserved
    assert validate_ico(bytes(bad)).score == 0.0
    bad_cnt = bytearray(valid)
    struct.pack_into("<H", bad_cnt, 4, 0)
    assert validate_ico(bytes(bad_cnt)).score == 0.0
    assert validate_ico(b"\x00\x00\x01\x00short").score == 0.0
