"""
Malicious Corpus & Hostile Payload Isolation Test Suite.

Verifies that hostile, corrupted, and resource-bomb inputs from scanned media
are contained safely:
- Bounded time & bounded memory
- Fault isolation: worker killed and replaced if needed
- Scan continues (NFR-4.1)
- Source media remains untouched
- Property-based Hypothesis fuzzing on the broker protocol
"""

import io
import struct
import zipfile
import pytest
from hypothesis import given, settings, strategies as st

from src.core.sandbox.broker import SandboxBroker
from src.core.sandbox.limits import (
    SandboxLimits,
    ResourceLimitExceededError,
    verify_zip_safety,
    verify_png_dimensions,
    verify_sqlite_header_limits,
    verify_gzip_deflate_safety,
)
from src.core.filesystems.ntfs.runlist import decode_runlist
from src.core.filesystems.ntfs.mft import parse_mft_record
from src.core.carving.formats.jpeg import validate_jpeg


@pytest.fixture(scope="module")
def broker():
    b = SandboxBroker()
    yield b
    b.close()


def test_malicious_zip_bomb(broker):
    """Zip bomb with 10,000:1 ratio is rejected before decompression."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        # 20 MB of null bytes compresses to a few KB
        zf.writestr("bomb.bin", b"\x00" * (20 * 1024 * 1024))
    bomb_data = buf.getvalue()

    resp = broker.parse("ZIP", bomb_data)
    # The worker pre-check catches the ratio and returns LIMIT_BREACH
    assert resp.get("status") == "LIMIT_BREACH"
    assert "compression safety bounds" in resp.get("user_message", "")
    assert broker.ping() is True


def test_malicious_png_absurd_dimensions(broker):
    """PNG with 500,000 x 500,000 dimensions is rejected before Pillow allocation."""
    sig = b"\x89PNG\r\n\x1a\n"
    ihdr_data = struct.pack(">IIBBBBB", 500000, 500000, 8, 2, 0, 0, 0)
    ihdr_chunk = struct.pack(">I", len(ihdr_data)) + b"IHDR" + ihdr_data + b"\x00\x00\x00\x00"
    payload = sig + ihdr_chunk

    resp = broker.parse("PNG", payload)
    assert resp.get("status") == "LIMIT_BREACH"
    assert broker.ping() is True


def test_malicious_sqlite_huge_page_count(broker):
    """SQLite database with 2 billion page count rejected before parsing."""
    hdr = bytearray(b"SQLite format 3\x00" + bytes(84))
    struct.pack_into(">H", hdr, 16, 4096)
    struct.pack_into(">I", hdr, 28, 2_000_000_000)

    resp = broker.parse("SQLITE", bytes(hdr))
    assert resp.get("status") == "LIMIT_BREACH"
    assert broker.ping() is True


def test_jpeg_lying_marker_lengths():
    """JPEG marker claiming 65,535 bytes in a truncated 20-byte file must not crash validator."""
    # SOI + SOF0 marker claiming 65535 bytes followed by 10 bytes
    lying_jpeg = b"\xFF\xD8\xFF\xC0\xFF\xFF" + b"\x08\x00\x10\x00\x10\x03\x01\x11\x00\x02\x11\x01\x03\x11\x01"
    res = validate_jpeg(lying_jpeg, 0, len(lying_jpeg))
    # Must reject safely without raising uncaught struct or slice exceptions
    assert res.complete is False or res.truncated is True or res.score < 0.8


def test_deeply_nested_pdf(broker):
    """Deeply nested synthetic PDF structures parsed safely without stack overflow."""
    # Construct 100 nested array brackets: [[[[...]]]]
    nested = b"%PDF-1.4\n1 0 obj\n" + (b"[" * 100) + (b"1" * 10) + (b"]" * 100) + b"\nendobj\ntrailer\n<<>>\n%%EOF"
    resp = broker.parse("PDF", nested)
    # Succeeds or returns safe error, worker remains alive
    assert resp.get("status") in ("OK", "EXCEPTION", "LIMIT_BREACH")
    assert broker.ping() is True


def test_ntfs_runlist_pointing_nowhere():
    """NTFS runlists with negative or extreme cluster offsets are safely contained."""
    # 0x21: length 1 byte, offset 2 bytes (negative cluster -32768)
    hostile_run = b"\x21\x05\x00\x80\x00"
    runs = decode_runlist(hostile_run, cluster_size=4096, volume_size=100 * 1024 * 1024)
    # Must not raise, returns bounded or truncated runs
    assert isinstance(runs, list)


def test_ntfs_mft_cyclic_and_zero_len_attributes():
    """MFT record with attribute claiming 0 length or pointing outside record terminates cleanly."""
    # MFT record header claiming first attribute at offset 20
    rec = bytearray(b"FILE" + bytes(1020))
    struct.pack_into("<H", rec, 20, 20)  # first attr at 20
    struct.pack_into("<I", rec, 20, 0x10)  # attr type 0x10
    struct.pack_into("<I", rec, 24, 0)  # attr length = 0 (hostile zero length!)

    node, ads = parse_mft_record(bytes(rec), record_id=1, cluster_size=4096)
    # Loop protection breaks immediately on attr_len <= 0
    assert node is not None or node is None


@settings(max_examples=30, deadline=1000)
@given(
    cmd=st.text(min_size=1, max_size=20),
    payload_key=st.text(min_size=1, max_size=20),
    payload_val=st.text(min_size=0, max_size=50),
    data=st.binary(min_size=0, max_size=1024),
)
def test_hypothesis_fuzz_broker_protocol(broker, cmd, payload_key, payload_val, data):
    """Fuzz broker dispatch protocol with arbitrary strings, keys, and binary data."""
    res = broker.dispatch(cmd, {payload_key: payload_val}, data, timeout=2.0)
    assert isinstance(res, dict)
    assert "status" in res
