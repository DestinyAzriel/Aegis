"""
Unit tests for src/core/media/ — ReadOnlyMedia contract, sector alignment,
4096-byte sector fixture, bad-sector fault injection, and write-ban enforcement.

Uses Hypothesis for property-based testing of read_at() correctness.
"""

import os
import threading
from typing import Optional
from unittest.mock import patch

import pytest
from hypothesis import given, settings, HealthCheck
from hypothesis import strategies as st

from src.core.media.base import ReadOnlyMedia
from src.core.media.memory import MemoryMedia
from src.core.media.errors import NotSupportedYet, MediaError


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_media(size: int = 65536, sector_size: int = 512) -> MemoryMedia:
    """Return a MemoryMedia backed by deterministic data."""
    data = bytes(i % 251 for i in range(size))  # prime modulus for variety
    return MemoryMedia(data, sector_size=sector_size, physical_sector_size=sector_size)


class FaultyMedia(ReadOnlyMedia):
    """
    Test double that wraps MemoryMedia but injects read errors at specified LBAs.
    """

    def __init__(
        self,
        data: bytes,
        bad_lbas: set,
        sector_size: int = 512,
        fill_byte: int = 0x00,
    ):
        super().__init__()
        self._data = data
        self._bad_lbas = set(bad_lbas)
        self._sector_size = sector_size
        self._physical_sector_size = sector_size
        self._fill_byte = fill_byte

    @property
    def size(self) -> int:
        return len(self._data)

    @property
    def sector_size(self) -> int:
        return self._sector_size

    @property
    def physical_sector_size(self) -> int:
        return self._physical_sector_size

    @property
    def identity(self):
        return {"path": "<faulty>", "type": "FAULTY"}

    @property
    def is_physical(self) -> bool:
        return False

    def _read_aligned(self, aligned_offset: int, aligned_length: int) -> bytes:
        result = bytearray()
        for lba in range(aligned_offset // self._sector_size,
                         (aligned_offset + aligned_length) // self._sector_size):
            lba_offset = lba * self._sector_size
            if lba in self._bad_lbas:
                # Record error and fill with placeholder
                self.record_error_range(lba_offset, lba_offset + self._sector_size)
                result.extend(bytes([self._fill_byte] * self._sector_size))
            else:
                end = min(lba_offset + self._sector_size, len(self._data))
                chunk = self._data[lba_offset:end]
                # Pad if near EOF
                chunk = chunk.ljust(self._sector_size, b"\x00")
                result.extend(chunk)
        return bytes(result)

    def close(self) -> None:
        super().close()


# ---------------------------------------------------------------------------
# Property-based tests
# ---------------------------------------------------------------------------

@given(
    size=st.integers(min_value=512, max_value=65536),
    offset=st.integers(min_value=0, max_value=65535),
    length=st.integers(min_value=1, max_value=4096),
)
@settings(max_examples=200, suppress_health_check=[HealthCheck.too_slow])
def test_read_at_returns_correct_bytes(size: int, offset: int, length: int):
    """Property: read_at(offset, length) must return exactly media[offset:offset+length]."""
    data = bytes(range(256)) * (size // 256 + 1)
    data = data[:size]
    media = MemoryMedia(data, sector_size=512)
    with media:
        result = media.read_at(offset, length)
        expected = data[offset:offset + length]
        assert result == expected, (
            f"read_at({offset}, {length}) on size={size}: "
            f"got {result!r}, expected {expected!r}"
        )


# ---------------------------------------------------------------------------
# Deterministic edge-case tests
# ---------------------------------------------------------------------------

class TestReadAtEdgeCases:
    def test_zero_length_returns_empty(self):
        m = make_media()
        assert m.read_at(0, 0) == b""

    def test_negative_length_returns_empty(self):
        m = make_media()
        assert m.read_at(0, -1) == b""

    def test_offset_at_eof_returns_empty(self):
        m = make_media(size=512)
        assert m.read_at(512, 1) == b""

    def test_offset_past_eof_returns_empty(self):
        m = make_media(size=512)
        assert m.read_at(600, 50) == b""

    def test_length_clamps_to_eof(self):
        data = bytes(range(256))
        m = MemoryMedia(data)
        result = m.read_at(200, 1000)  # would exceed EOF
        assert result == data[200:], "must clamp to EOF, not raise"

    def test_mid_sector_start(self):
        data = bytes(range(256)) * 4  # 1024 bytes
        m = MemoryMedia(data, sector_size=512)
        result = m.read_at(100, 50)
        assert result == data[100:150]

    def test_straddle_sector_boundary(self):
        """Read that spans two 512-byte sectors."""
        data = bytes(i % 256 for i in range(2048))
        m = MemoryMedia(data, sector_size=512)
        # Read from offset 490 to 530 — crosses the 512-byte boundary
        result = m.read_at(490, 40)
        assert result == data[490:530]

    def test_exact_sector_read(self):
        data = bytes(range(256)) * 2
        m = MemoryMedia(data, sector_size=512)
        result = m.read_at(0, 512)
        assert result == data[:512]

    def test_negative_offset_raises(self):
        m = make_media()
        with pytest.raises(ValueError, match="negative"):
            m.read_at(-1, 100)

    def test_read_after_close_raises(self):
        m = make_media()
        m.close()
        with pytest.raises(RuntimeError):
            m.read_at(0, 10)


class TestSectorSizes:
    def test_4096_sector_read_aligned(self):
        """4Kn sector: read_at must align to 4096-byte boundaries."""
        sector_size = 4096
        data = bytes(i % 256 for i in range(sector_size * 4))
        m = MemoryMedia(data, sector_size=sector_size, physical_sector_size=sector_size)
        # Unaligned read — should be handled internally
        result = m.read_at(100, 200)
        assert result == data[100:300]

    def test_4096_sector_straddle(self):
        sector_size = 4096
        data = bytes(i % 256 for i in range(sector_size * 2))
        m = MemoryMedia(data, sector_size=sector_size, physical_sector_size=sector_size)
        result = m.read_at(4000, 200)  # crosses 4096-byte boundary
        assert result == data[4000:4200]

    def test_512e_logical_sector(self):
        """512e: logical=512, physical=4096. read_at honours logical alignment."""
        data = bytes(i % 256 for i in range(4096))
        m = MemoryMedia(data, sector_size=512, physical_sector_size=4096)
        result = m.read_at(300, 100)
        assert result == data[300:400]


class TestFaultyMedia:
    def _make_faulty(self, bad_lbas=(2,), size=4096):
        data = bytes(i % 256 for i in range(size))
        return FaultyMedia(data, bad_lbas=set(bad_lbas), sector_size=512)

    def test_bad_sector_fills_with_placeholder(self):
        m = self._make_faulty(bad_lbas={2})  # LBA 2 = offset 1024
        result = m.read_at(1024, 512)
        assert result == bytes(512)  # fill_byte=0x00

    def test_bad_sector_records_error_map(self):
        m = self._make_faulty(bad_lbas={2})
        m.read_at(0, 2048)  # reads LBAs 0, 1, 2, 3
        errors = m.read_error_map
        assert any(start == 1024 for start, _ in errors), (
            f"LBA 2 (offset 1024) should be in error map, got {errors}"
        )

    def test_good_sectors_still_readable(self):
        data = bytes(range(256)) * 16
        m = FaultyMedia(data, bad_lbas={3}, sector_size=512)  # only LBA 3 is bad
        # Read from LBA 0 (offset 0, length 512)
        result = m.read_at(0, 512)
        assert result == data[:512]

    def test_scan_continues_after_bad_sector(self):
        """Fault isolation: bad sector must not raise, scan continues."""
        data = bytes(range(256)) * 16
        m = FaultyMedia(data, bad_lbas={1}, sector_size=512)
        # Scan through bad sector
        chunks = list(m.iter_chunks(start=0, end=2048, chunk_size=512, prefetch=False))
        assert len(chunks) == 4, "Should yield 4 chunks including the bad one"


class TestWriteBan:
    def test_write_raises(self):
        m = make_media()
        with pytest.raises(AttributeError, match="sacred"):
            m.write(b"data")

    def test_writelines_raises(self):
        m = make_media()
        with pytest.raises(AttributeError, match="sacred"):
            m.writelines([b"a", b"b"])

    def test_truncate_raises(self):
        m = make_media()
        with pytest.raises(AttributeError, match="sacred"):
            m.truncate(0)

    def test_flush_raises(self):
        m = make_media()
        with pytest.raises(AttributeError, match="sacred"):
            m.flush()


class TestIterChunks:
    def test_basic_iteration(self):
        data = bytes(range(256)) * 4
        m = MemoryMedia(data)
        collected = b"".join(chunk for _, chunk in m.iter_chunks(chunk_size=256, prefetch=False))
        assert collected == data

    def test_overlap(self):
        data = bytes(range(100))
        m = MemoryMedia(data)
        offsets = [off for off, _ in m.iter_chunks(start=0, end=100, chunk_size=20, overlap=5, prefetch=False)]
        assert offsets[0] == 0
        assert offsets[1] == 15

    def test_prefetch_iteration(self):
        data = bytes(i % 256 for i in range(4096))
        m = MemoryMedia(data)
        collected = b"".join(chunk for _, chunk in m.iter_chunks(chunk_size=512, prefetch=True))
        assert collected == data

    def test_start_past_end_yields_nothing(self):
        m = make_media(size=512)
        chunks = list(m.iter_chunks(start=1000, end=2000, prefetch=False))
        assert chunks == []


class TestContextManager:
    def test_context_manager_closes(self):
        data = bytes(10)
        m = MemoryMedia(data)
        with m:
            assert m.read_at(0, 5) == data[:5]
        # After exiting context, media should be closed
        with pytest.raises(RuntimeError):
            m.read_at(0, 5)


class TestConcurrency:
    def test_concurrent_reads_safe(self):
        """Multiple threads calling read_at simultaneously must not corrupt data."""
        data = bytes(i % 256 for i in range(65536))
        m = MemoryMedia(data, sector_size=512)
        results = {}
        errors = []

        def reader(offset: int, length: int):
            try:
                results[(offset, length)] = m.read_at(offset, length)
            except Exception as e:
                errors.append(e)

        threads = [
            threading.Thread(target=reader, args=(i * 1024, 512))
            for i in range(16)
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert not errors, f"Concurrent read errors: {errors}"
        for (offset, length), result in results.items():
            assert result == data[offset:offset + length], f"Mismatch at offset {offset}"


class TestIdentity:
    def test_identity_returns_copy(self):
        """identity property must return a copy, not the internal dict."""
        m = make_media()
        id1 = m.identity
        id1["tampered"] = True
        id2 = m.identity
        assert "tampered" not in id2


class TestNotSupportedYet:
    def test_ewf_raises(self):
        from src.core.media.ewf import EWFMedia
        with pytest.raises(NotSupportedYet):
            EWFMedia("test.e01")

    def test_vmdk_raises(self):
        from src.core.media.vmdk import VMDKMedia
        with pytest.raises(NotSupportedYet):
            VMDKMedia("test.vmdk")


class TestFactory:
    def test_open_raw_image(self, tmp_path):
        from src.core.media.factory import open_media
        img = tmp_path / "test.img"
        img.write_bytes(bytes(1024))
        with open_media(str(img)) as m:
            assert m.size == 1024
            assert not m.is_physical

    def test_open_ewf_raises_not_supported(self, tmp_path):
        from src.core.media.factory import open_media
        fake = tmp_path / "test.e01"
        fake.write_bytes(b"fake")
        with pytest.raises(NotSupportedYet):
            open_media(str(fake))

    def test_open_vmdk_raises_not_supported(self, tmp_path):
        from src.core.media.factory import open_media
        fake = tmp_path / "test.vmdk"
        fake.write_bytes(b"fake")
        with pytest.raises(NotSupportedYet):
            open_media(str(fake))

    def test_open_segmented(self, tmp_path):
        from src.core.media.factory import open_media
        # Create three segments
        for i in range(1, 4):
            seg = tmp_path / f"disk.{i:03d}"
            seg.write_bytes(bytes([i] * 512))
        with open_media(str(tmp_path / "disk.001")) as m:
            assert m.size == 1536  # 3 × 512

