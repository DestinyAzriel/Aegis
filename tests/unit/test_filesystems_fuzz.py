"""
Fuzz-style tests for filesystem parsers.

Verifies that random byte inputs never cause uncaught exceptions.
All parsers must be defensive: return empty results or CORRUPTED nodes,
never crash.

Uses Hypothesis for property-based generation where available,
with a pure-random fallback for environments where Hypothesis is not installed.
"""

from __future__ import annotations

import os
import sys
import struct

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from src.core.filesystems.ntfs.mft import apply_fixups, parse_mft_record
from src.core.filesystems.ntfs.runlist import decode_runlist
from src.core.filesystems.fat.directory import parse_fat_directory_entries
from src.core.filesystems.fat.exfat import parse_exfat_directory_entries
from src.core.filesystems.fat.fat_table import walk_cluster_chain
from src.core.filesystems.model import NodeState

# ---------------------------------------------------------------------------
# Try to import Hypothesis; fall back to a simple random loop decorator.
# ---------------------------------------------------------------------------
try:
    from hypothesis import given, settings, HealthCheck
    from hypothesis import strategies as st
    HAS_HYPOTHESIS = True
except ImportError:
    HAS_HYPOTHESIS = False


def _random_bytes(size: int = 256) -> bytes:
    return os.urandom(size)


# ---------------------------------------------------------------------------
# NTFS fixup fuzz
# ---------------------------------------------------------------------------

class TestNtfsFixupFuzz:
    @pytest.mark.parametrize("_", range(50))
    def test_apply_fixups_never_raises(self, _):
        data = _random_bytes(1024)
        try:
            is_valid, result = apply_fixups(data)
            assert isinstance(is_valid, bool)
            assert isinstance(result, bytearray)
        except Exception as exc:
            pytest.fail(f"apply_fixups raised {type(exc).__name__}: {exc}")

    @pytest.mark.parametrize("size", [0, 1, 47, 48, 512, 1023, 1024, 4096])
    def test_apply_fixups_various_sizes(self, size):
        data = _random_bytes(size)
        try:
            apply_fixups(data)
        except Exception as exc:
            pytest.fail(f"apply_fixups raised on size={size}: {exc}")


class TestNtfsParseMftRecordFuzz:
    @pytest.mark.parametrize("_", range(50))
    def test_parse_mft_record_never_raises(self, _):
        data = _random_bytes(1024)
        try:
            node, ads = parse_mft_record(data, record_id=0, cluster_size=4096, volume_size=None)
            # Must return None or FsNode; FsNode state is CORRUPTED or valid enum value
            if node is not None:
                assert node.state in list(NodeState)
        except Exception as exc:
            pytest.fail(f"parse_mft_record raised {type(exc).__name__}: {exc}")

    @pytest.mark.parametrize("size", [0, 1, 47, 100, 512, 1024])
    def test_parse_mft_record_various_sizes(self, size):
        data = _random_bytes(size)
        try:
            parse_mft_record(data, 0, 4096)
        except Exception as exc:
            pytest.fail(f"parse_mft_record raised on size={size}: {exc}")

    def test_file_magic_with_scrambled_body(self):
        """FILE magic but completely random body — must still not crash."""
        for _ in range(20):
            buf = bytearray(_random_bytes(1024))
            buf[0:4] = b"FILE"
            try:
                node, ads = parse_mft_record(bytes(buf), 0, 4096)
            except Exception as exc:
                pytest.fail(f"parse_mft_record raised on FILE+random body: {exc}")


# ---------------------------------------------------------------------------
# NTFS runlist fuzz
# ---------------------------------------------------------------------------

class TestRunlistFuzz:
    @pytest.mark.parametrize("_", range(100))
    def test_decode_runlist_never_hangs_or_raises(self, _):
        data = _random_bytes(256)
        try:
            runs = decode_runlist(data, cluster_size=512, volume_size=100 * 1024 * 1024)
            assert isinstance(runs, list)
            # Runs must not be absurdly large (bounded by volume_size / cluster_size)
            for r in runs:
                assert r.length_bytes >= 0
        except Exception as exc:
            pytest.fail(f"decode_runlist raised {type(exc).__name__}: {exc}")

    @pytest.mark.parametrize("size", [0, 1, 2, 3, 100])
    def test_decode_runlist_short_inputs(self, size):
        data = _random_bytes(size)
        try:
            decode_runlist(data, cluster_size=512)
        except Exception as exc:
            pytest.fail(f"decode_runlist raised on size={size}: {exc}")


# ---------------------------------------------------------------------------
# FAT directory entry fuzz
# ---------------------------------------------------------------------------

class TestFatDirectoryFuzz:
    @pytest.mark.parametrize("fat_type", ["FAT12", "FAT16", "FAT32"])
    @pytest.mark.parametrize("_", range(20))
    def test_parse_fat_directory_entries_never_raises(self, fat_type, _):
        data = _random_bytes(512)
        try:
            entries = parse_fat_directory_entries(data, fat_type)
            assert isinstance(entries, list)
        except Exception as exc:
            pytest.fail(f"parse_fat_directory_entries raised {type(exc).__name__}: {exc}")

    @pytest.mark.parametrize("size", [0, 1, 31, 32, 64, 320])
    def test_parse_fat_directory_various_sizes(self, size):
        data = _random_bytes(size)
        try:
            parse_fat_directory_entries(data, "FAT32")
        except Exception as exc:
            pytest.fail(f"parse_fat_directory_entries raised on size={size}: {exc}")

    @pytest.mark.parametrize("_", range(20))
    def test_parse_exfat_directory_entries_never_raises(self, _):
        data = _random_bytes(512)
        try:
            entries = parse_exfat_directory_entries(data)
            assert isinstance(entries, list)
        except Exception as exc:
            pytest.fail(f"parse_exfat_directory_entries raised {type(exc).__name__}: {exc}")


# ---------------------------------------------------------------------------
# FAT table / cluster chain fuzz
# ---------------------------------------------------------------------------

class TestFatChainFuzz:
    @pytest.mark.parametrize("fat_type", ["FAT12", "FAT16", "FAT32"])
    @pytest.mark.parametrize("_", range(20))
    def test_walk_cluster_chain_never_raises(self, fat_type, _):
        fat_bytes = _random_bytes(512)
        start = int.from_bytes(os.urandom(2), "little") % 128
        try:
            chain = walk_cluster_chain(fat_bytes, start_cluster=start, fat_type=fat_type, max_clusters=1000)
            assert isinstance(chain, list)
            assert len(chain) <= 1000
        except Exception as exc:
            pytest.fail(f"walk_cluster_chain raised {type(exc).__name__}: {exc}")


# ---------------------------------------------------------------------------
# Optional Hypothesis-based property tests
# ---------------------------------------------------------------------------

if HAS_HYPOTHESIS:
    @given(data=st.binary(min_size=0, max_size=4096))
    @settings(max_examples=200, suppress_health_check=[HealthCheck.too_slow])
    def test_hypothesis_mft_record_never_raises(data):
        try:
            parse_mft_record(data, 0, 4096, volume_size=10 * 1024 * 1024)
        except Exception as exc:
            raise AssertionError(f"parse_mft_record raised: {exc}") from exc

    @given(data=st.binary(min_size=0, max_size=1024))
    @settings(max_examples=200, suppress_health_check=[HealthCheck.too_slow])
    def test_hypothesis_runlist_never_raises(data):
        try:
            decode_runlist(data, cluster_size=512, volume_size=10 * 1024 * 1024)
        except Exception as exc:
            raise AssertionError(f"decode_runlist raised: {exc}") from exc

    @given(data=st.binary(min_size=0, max_size=1024))
    @settings(max_examples=200, suppress_health_check=[HealthCheck.too_slow])
    def test_hypothesis_fat_directory_never_raises(data):
        try:
            parse_fat_directory_entries(data, "FAT32")
        except Exception as exc:
            raise AssertionError(f"parse_fat_directory_entries raised: {exc}") from exc

