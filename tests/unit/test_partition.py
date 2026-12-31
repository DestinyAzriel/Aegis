"""
Unit tests for src/core/partition.py — MBR, extended EBR chains with loop protection,
GPT, backup GPT fallback, overlapping partitions, hybrid MBR/GPT, truncation,
zero-length entries, and exact unallocated range calculation.
"""

import struct
import zlib
import pytest

from tests.fixtures.make_images import (
    make_mbr_image,
    make_gpt_image,
    make_gpt_corrupted_primary,
    make_ebr_image,
    make_overlapping_image,
    make_hybrid_mbr_gpt_image,
    make_truncated_image,
    make_zero_length_entry_image,
)
from src.core.partition import (
    parse_mbr,
    parse_gpt,
    get_partition_map,
    compute_unallocated_ranges,
)


class TestMBRParsing:
    def test_mbr_signature(self, tmp_path):
        img = make_mbr_image(tmp_path / "mbr.img")
        result = parse_mbr(str(img))
        assert result["type"] == "MBR"

    def test_mbr_partitions(self, tmp_path):
        img = make_mbr_image(tmp_path / "mbr.img")
        result = parse_mbr(str(img))
        partitions = result["partitions"]
        assert len(partitions) >= 2

    def test_mbr_first_partition_bootable(self, tmp_path):
        img = make_mbr_image(tmp_path / "mbr.img")
        result = parse_mbr(str(img))
        p = result["partitions"][0]
        assert p.get("bootable") is True

    def test_invalid_mbr_raises(self, tmp_path):
        bad = tmp_path / "bad.img"
        bad.write_bytes(bytes(512))
        with pytest.raises(Exception, match="[Ii]nvalid|signature"):
            parse_mbr(str(bad))


class TestExtendedPartitionsEBR:
    def test_ebr_chain_walking(self, tmp_path):
        """Extended partition parses primary + 2 logical partitions."""
        img = make_ebr_image(tmp_path / "ebr_valid.img", loop=False)
        result = parse_mbr(str(img))
        parts = result["partitions"]
        # Expect Primary FAT32, Extended partition, and 2 Logical partitions
        logical_parts = [p for p in parts if p.get("is_logical")]
        assert len(logical_parts) == 2
        assert logical_parts[0]["start_sector"] == 201
        assert logical_parts[0]["size_sectors"] == 100
        assert logical_parts[1]["start_sector"] == 501
        assert logical_parts[1]["size_sectors"] == 150
        assert result["ebr_loop_detected"] is False

    def test_ebr_cycle_protection_prevents_hang(self, tmp_path):
        """Cyclic EBR pointing back to earlier EBR terminates cleanly without infinite loop."""
        img = make_ebr_image(tmp_path / "ebr_loop.img", loop=True)
        result = parse_mbr(str(img))
        assert result["ebr_loop_detected"] is True
        parts = result["partitions"]
        logical_parts = [p for p in parts if p.get("is_logical")]
        # Chain stopped after detecting loop rather than hanging forever
        assert len(logical_parts) >= 1


class TestOverlappingAndEdgeCases:
    def test_overlapping_partitions_flagged_not_crashed(self, tmp_path):
        """Overlapping partition boundaries are detected and flagged on both partitions."""
        img = make_overlapping_image(tmp_path / "overlap.img")
        result = parse_mbr(str(img))
        assert result["has_overlap"] is True
        parts = result["partitions"]
        assert any(p.get("is_overlapping") for p in parts)
        # Verify parser did not crash and retained both records
        assert len(parts) == 2

    def test_truncated_partition_flagged(self, tmp_path):
        """Partition extending past physical/image size is flagged as truncated."""
        img = make_truncated_image(tmp_path / "truncated.img")
        result = parse_mbr(str(img))
        assert result["has_truncated"] is True
        p = result["partitions"][0]
        assert p.get("is_truncated") is True

    def test_zero_length_entry_handled(self, tmp_path):
        """Partition entries with 0 sectors are parsed without divide-by-zero or range errors."""
        img = make_zero_length_entry_image(tmp_path / "zero_len.img")
        result = parse_mbr(str(img))
        parts = result["partitions"]
        zero_part = next((p for p in parts if p["size_sectors"] == 0), None)
        assert zero_part is not None
        assert zero_part.get("has_zero_length") is True


class TestGPTParsing:
    def test_gpt_signature(self, tmp_path):
        img = make_gpt_image(tmp_path / "gpt.img")
        result = parse_gpt(str(img))
        assert result["type"] == "GPT"

    def test_gpt_partitions_count(self, tmp_path):
        img = make_gpt_image(tmp_path / "gpt.img")
        result = parse_gpt(str(img))
        assert len(result["partitions"]) == 2

    def test_gpt_backup_header_fallback(self, tmp_path):
        """When primary GPT header is corrupted, backup header at last LBA is used."""
        img = make_gpt_corrupted_primary(tmp_path / "gpt_corrupted.img")
        result = parse_gpt(str(img))
        assert result["type"] == "GPT"
        assert result["is_backup_header"] is True
        assert len(result["partitions"]) == 2

    def test_hybrid_mbr_gpt_detected(self, tmp_path):
        """Hybrid MBR/GPT image is identified with both GPT partitions and MBR partitions."""
        img = make_hybrid_mbr_gpt_image(tmp_path / "hybrid.img")
        result = get_partition_map(str(img))
        assert result["type"] == "GPT"
        assert result.get("is_hybrid") is True
        assert len(result.get("hybrid_mbr_partitions", [])) >= 1


class TestUnallocatedRangeComputation:
    def test_exact_unallocated_ranges_off_by_one(self):
        """
        Unallocated ranges must be mathematically exact:
        Disk: 1000 sectors (0..999).
        Partition 1: LBA 100..299 (size 200).
        Partition 2: LBA 500..799 (size 300).
        Expected unallocated gaps:
          Gap 1: 0..99 (size 100)
          Gap 2: 300..499 (size 200)
          Gap 3: 800..999 (size 200)
        """
        partitions = [
            {"start_sector": 100, "size_sectors": 200},
            {"start_sector": 500, "size_sectors": 300},
        ]
        media_size_bytes = 1000 * 512
        ranges = compute_unallocated_ranges(media_size_bytes, partitions, sector_size=512)

        assert len(ranges) == 3

        # Gap 1: 0 to 99
        assert ranges[0]["start_sector"] == 0
        assert ranges[0]["end_sector"] == 99
        assert ranges[0]["size_sectors"] == 100
        assert ranges[0]["size_bytes"] == 100 * 512

        # Gap 2: 300 to 499
        assert ranges[1]["start_sector"] == 300
        assert ranges[1]["end_sector"] == 499
        assert ranges[1]["size_sectors"] == 200
        assert ranges[1]["size_bytes"] == 200 * 512

        # Gap 3: 800 to 999
        assert ranges[2]["start_sector"] == 800
        assert ranges[2]["end_sector"] == 999
        assert ranges[2]["size_sectors"] == 200
        assert ranges[2]["size_bytes"] == 200 * 512

        # Off-by-one assertion: every range must satisfy end - start + 1 == size
        for r in ranges:
            assert r["end_sector"] - r["start_sector"] + 1 == r["size_sectors"]

        # Sum of all partition sectors + unallocated sectors must exactly equal 1000
        total_unallocated = sum(r["size_sectors"] for r in ranges)
        total_allocated = sum(p["size_sectors"] for p in partitions)
        assert total_allocated + total_unallocated == 1000

    def test_unallocated_ranges_empty_partitions(self):
        """With zero partitions, the whole disk is one unallocated range."""
        media_size = 2048 * 512
        ranges = compute_unallocated_ranges(media_size, [], sector_size=512)
        assert len(ranges) == 1
        assert ranges[0]["start_sector"] == 0
        assert ranges[0]["end_sector"] == 2047
        assert ranges[0]["size_sectors"] == 2048
