"""
Unit tests for the NTFS filesystem engine.

Tests cover:
- Boot sector parsing (bytes/sector, cluster size, record size with negative-exponent encoding)
- apply_fixups() on valid vs torn records
- decode_runlist() on known byte sequences
- parse_mft_record() on synthetic data
- parse_standard_information() and parse_file_name()
- NtfsFileSystem.probe() and walk() on a synthetic volume
"""

from __future__ import annotations

import struct
import os
import sys
import tempfile
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from src.core.filesystems.ntfs.boot import NtfsBootSector
from src.core.filesystems.ntfs.mft import apply_fixups, parse_mft_record
from src.core.filesystems.ntfs.runlist import decode_runlist
from src.core.filesystems.ntfs.attributes import (
    parse_standard_information,
    parse_file_name,
)
from src.core.filesystems.ntfs.parser import NtfsFileSystem
from src.core.filesystems.model import NodeState, NodeKind
from src.core.media.memory import MemoryMedia
from tests.fixtures.make_fs_images import make_ntfs_volume


# ---------------------------------------------------------------------------
# Boot sector tests
# ---------------------------------------------------------------------------

class TestNtfsBootSector:
    def _make_boot(
        self,
        bps: int = 512,
        spc: int = 8,
        total_sec: int = 0x10000,
        mft_lcn: int = 4,
        clusters_per_rec: int = 0xF6,  # -10 → 2^10 = 1024
    ) -> bytes:
        b = bytearray(512)
        b[0:3] = b"\xEB\x52\x90"
        b[3:11] = b"NTFS    "
        struct.pack_into("<H", b, 11, bps)
        b[13] = spc
        struct.pack_into("<Q", b, 40, total_sec)
        struct.pack_into("<Q", b, 48, mft_lcn)
        b[64] = clusters_per_rec
        b[510] = 0x55
        b[511] = 0xAA
        return bytes(b)

    def test_bytes_per_sector_and_cluster(self):
        boot = NtfsBootSector.from_bytes(self._make_boot(bps=512, spc=8))
        assert boot.bytes_per_sector == 512
        assert boot.sectors_per_cluster == 8
        assert boot.cluster_size == 4096

    def test_negative_exponent_record_size(self):
        """0xF6 = -10 as signed byte → record_size = 2^10 = 1024."""
        boot = NtfsBootSector.from_bytes(self._make_boot(clusters_per_rec=0xF6))
        assert boot.record_size == 1024

    def test_positive_cluster_record_size(self):
        """Value 1 = 1 cluster = cluster_size bytes for record."""
        boot = NtfsBootSector.from_bytes(self._make_boot(spc=8, clusters_per_rec=1))
        assert boot.record_size == 4096  # 1 cluster × 4096 bytes

    def test_mft_lcn_stored(self):
        boot = NtfsBootSector.from_bytes(self._make_boot(mft_lcn=12))
        assert boot.mft_lcn == 12

    def test_volume_size_computed(self):
        boot = NtfsBootSector.from_bytes(self._make_boot(total_sec=0x8000, bps=512))
        # volume_size = total_sectors * bytes_per_sector
        assert boot.volume_size == 0x8000 * 512


# ---------------------------------------------------------------------------
# Fixup tests
# ---------------------------------------------------------------------------

class TestApplyFixups:
    def _valid_record(self, record_size: int = 1024) -> bytes:
        """Make a minimal FILE record with valid update sequence."""
        buf = bytearray(record_size)
        buf[0:4] = b"FILE"
        usa_offset = 48
        usa_count = (record_size // 512) + 1
        struct.pack_into("<H", buf, 4, usa_offset)
        struct.pack_into("<H", buf, 6, usa_count)
        struct.pack_into("<H", buf, 20, 56)  # first attr offset (past USA)
        struct.pack_into("<H", buf, 22, 1)   # flags: in-use

        # Write USN value 0xBEEF
        usn = b"\xBE\xEF"
        buf[usa_offset] = usn[0]
        buf[usa_offset + 1] = usn[1]

        num_sectors = record_size // 512
        for s in range(num_sectors):
            sector_end = (s + 1) * 512
            orig = buf[sector_end - 2 : sector_end]
            repl_off = usa_offset + 2 + s * 2
            buf[repl_off : repl_off + 2] = orig
            buf[sector_end - 2 : sector_end] = usn

        return bytes(buf)

    def test_valid_record_passes(self):
        raw = self._valid_record(1024)
        is_valid, patched = apply_fixups(raw)
        assert is_valid is True
        assert patched[0:4] == bytearray(b"FILE")

    def test_torn_record_detected(self):
        """Tamper the last 2 bytes of sector 1 to simulate a torn write."""
        raw = bytearray(self._valid_record(1024))
        raw[510] = 0xDE   # corrupt — doesn't match USN 0xBEEF
        raw[511] = 0xAD
        is_valid, _ = apply_fixups(bytes(raw))
        assert is_valid is False

    def test_too_short_returns_invalid(self):
        is_valid, _ = apply_fixups(b"\x00" * 10)
        assert is_valid is False

    def test_bad_magic_returns_invalid(self):
        buf = bytearray(1024)
        buf[0:4] = b"JUNK"
        is_valid, _ = apply_fixups(bytes(buf))
        assert is_valid is False


# ---------------------------------------------------------------------------
# Runlist tests
# ---------------------------------------------------------------------------

class TestDecodeRunlist:
    def test_simple_contiguous_run(self):
        """Single run: 3 clusters at LCN 10, encoded as [0x11, 0x03, 0x0A]."""
        # 0x11 → length field = 1 byte, offset field = 1 byte
        runlist = bytes([0x11, 0x03, 0x0A, 0x00])
        runs = decode_runlist(runlist, cluster_size=4096, volume_size=None)
        assert len(runs) == 1
        assert runs[0].length_bytes == 3 * 4096
        assert runs[0].start_byte == 10 * 4096
        assert runs[0].is_sparse is False

    def test_sparse_run(self):
        """Offset bytes = 0 → sparse run."""
        # 0x01 = length 1 byte, offset 0 bytes → sparse
        runlist = bytes([0x01, 0x05, 0x00])
        runs = decode_runlist(runlist, cluster_size=512, volume_size=None)
        assert len(runs) == 1
        assert runs[0].is_sparse is True

    def test_multiple_runs_relative_offsets(self):
        """Two runs: [3 clusters @ LCN 5], [2 clusters @ LCN 15 (relative +10)]."""
        runlist = bytes([
            0x11, 0x03, 0x05,   # 3 clusters starting at LCN 5
            0x11, 0x02, 0x0A,   # 2 clusters starting at LCN 5+10 = 15
            0x00                # terminator
        ])
        runs = decode_runlist(runlist, cluster_size=4096, volume_size=None)
        assert len(runs) == 2
        assert runs[0].start_byte == 5 * 4096
        assert runs[1].start_byte == 15 * 4096

    def test_negative_relative_offset(self):
        """Signed negative relative offset decodes correctly."""
        # LCN 20 → LCN 20-5 = 15 (relative offset = -5 as signed byte = 0xFB)
        runlist = bytes([
            0x11, 0x03, 0x14,   # 3 clusters @ LCN 20
            0x11, 0x02, 0xFB,   # 2 clusters @ LCN 20 + (-5) = 15
            0x00
        ])
        runs = decode_runlist(runlist, cluster_size=4096, volume_size=None)
        assert len(runs) == 2
        assert runs[1].start_byte == 15 * 4096

    def test_empty_runlist(self):
        runs = decode_runlist(bytes([0x00]), cluster_size=512)
        assert runs == []

    def test_random_bytes_never_raises(self):
        """Fuzz: arbitrary bytes must not raise, may return empty or partial list."""
        import os as _os
        for _ in range(50):
            data = _os.urandom(256)
            try:
                runs = decode_runlist(data, cluster_size=512, volume_size=100 * 1024 * 1024)
                assert isinstance(runs, list)
            except Exception as exc:
                pytest.fail(f"decode_runlist raised {exc} on random input")


# ---------------------------------------------------------------------------
# MFT record parsing tests
# ---------------------------------------------------------------------------

class TestParseMftRecord:
    def test_too_short_returns_none(self):
        result, ads = parse_mft_record(b"\x00" * 20, 0, 4096)
        assert result is None
        assert ads == []

    def test_non_file_magic_returns_corrupted(self):
        buf = bytearray(1024)
        buf[0:4] = b"JUNK"
        # Apply minimal USA so fixup passes shape check
        struct.pack_into("<H", buf, 4, 48)
        struct.pack_into("<H", buf, 6, 3)
        result, ads = parse_mft_record(bytes(buf), 99, 4096)
        assert result is not None
        assert result.state == NodeState.CORRUPTED

    def test_valid_synthetic_record_from_fixture(self):
        path, truth = make_ntfs_volume()
        from src.core.media.image import RawImageMedia
        media = RawImageMedia(path)
        mft_offset = truth["mft_offset"]
        rec_size = truth["record_size"]
        cluster_size = truth["cluster_size"]
        # Record 12: hello.txt
        rec_bytes = media.read_at(mft_offset + 12 * rec_size, rec_size)
        node, ads = parse_mft_record(rec_bytes, 12, cluster_size)
        assert node is not None
        assert node.name == "hello.txt"
        assert node.state == NodeState.ALLOCATED
        assert node.resident_data == b"Hello World"
        media.close()
        os.unlink(path)

    def test_deleted_record_state(self):
        path, truth = make_ntfs_volume()
        from src.core.media.image import RawImageMedia
        import os as _os
        media = RawImageMedia(path)
        mft_offset = truth["mft_offset"]
        rec_size = truth["record_size"]
        rec_bytes = media.read_at(mft_offset + 13 * rec_size, rec_size)
        node, _ = parse_mft_record(rec_bytes, 13, truth["cluster_size"])
        assert node is not None
        assert node.state == NodeState.DELETED
        assert "deleted.txt" in node.name
        media.close()
        os.unlink(path)


# ---------------------------------------------------------------------------
# Attribute parsing tests
# ---------------------------------------------------------------------------

class TestAttributeParsing:
    def test_standard_information_timestamps(self):
        """parse_standard_information returns four timestamps."""
        # Build a 48-byte $SI content block with known filetime
        ft = 132800000000000000   # 2022-01-01T00:00:00 UTC (approx)
        content = bytearray(48)
        for i in range(4):
            struct.pack_into("<Q", content, i * 8, ft)
        ts, attrs = parse_standard_information(bytes(content))
        assert ts.created is not None
        assert ts.modified is not None
        assert ts.source_attribute == "$SI"

    def test_file_name_win32_namespace(self):
        """parse_file_name returns filename and parent ref for Win32 namespace."""
        name = "hello.txt"
        name_utf16 = name.encode("utf-16-le")
        ft = 132800000000000000
        content = bytearray(66 + len(name_utf16))
        # parent reference: record 5, seq 1
        struct.pack_into("<Q", content, 0, (5 & 0xFFFFFFFFFFFF) | (1 << 48))
        for i in range(4):
            struct.pack_into("<Q", content, 8 + i * 8, ft)
        content[64] = len(name)
        content[65] = 1   # Win32 namespace
        content[66:] = name_utf16

        parent_rec, seq, fname, namespace, ts = parse_file_name(bytes(content))
        assert fname == "hello.txt"
        assert parent_rec == 5
        assert namespace == 1

    def test_file_name_too_short_safe(self):
        """Very short content must not raise."""
        result = parse_file_name(b"\x00" * 10)
        assert result is not None  # returns a tuple, may have empty name


# ---------------------------------------------------------------------------
# NtfsFileSystem integration tests
# ---------------------------------------------------------------------------

class TestNtfsFileSystemIntegration:
    def setup_method(self):
        self.path, self.truth = make_ntfs_volume()

    def teardown_method(self):
        import os as _os
        try:
            _os.unlink(self.path)
        except OSError:
            pass

    def test_probe_returns_1(self):
        from src.core.media.image import RawImageMedia
        media = RawImageMedia(self.path)
        fs = NtfsFileSystem(media)
        assert fs.probe() == 1.0
        media.close()

    def test_walk_yields_allocated_file(self):
        from src.core.media.image import RawImageMedia
        media = RawImageMedia(self.path)
        fs = NtfsFileSystem(media)
        nodes = list(fs.walk())
        names = [n.name for n in nodes]
        assert "hello.txt" in names
        media.close()

    def test_walk_yields_deleted_file(self):
        from src.core.media.image import RawImageMedia
        media = RawImageMedia(self.path)
        fs = NtfsFileSystem(media)
        nodes = list(fs.walk())
        deleted = [n for n in nodes if n.state == NodeState.DELETED]
        assert any("deleted" in n.name for n in deleted)
        media.close()

    def test_resident_data_readable(self):
        from src.core.media.image import RawImageMedia
        media = RawImageMedia(self.path)
        fs = NtfsFileSystem(media)
        nodes = list(fs.walk())
        hello = next((n for n in nodes if n.name == "hello.txt"), None)
        assert hello is not None
        assert hello.resident_data == b"Hello World"
        media.close()

    def test_walk_does_not_raise_on_corrupt_records(self):
        """Bit-flip some MFT records; walk must still complete without raising."""
        import os as _os
        import shutil
        corrupt_path = self.path + ".corrupt"
        shutil.copy(self.path, corrupt_path)
        with open(corrupt_path, "r+b") as f:
            f.seek(self.truth["mft_offset"] + 20 * self.truth["record_size"])
            f.write(b"\xFF" * 64)  # corrupt record 20
        from src.core.media.image import RawImageMedia
        media = RawImageMedia(corrupt_path)
        fs = NtfsFileSystem(media)
        nodes = list(fs.walk())  # must not raise
        assert isinstance(nodes, list)
        media.close()
        _os.unlink(corrupt_path)

