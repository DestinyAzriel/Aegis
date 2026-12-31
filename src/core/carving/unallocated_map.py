"""
Unallocated and unaccounted space range computer for filesystem-aware carving.
"""

from __future__ import annotations

import logging
from enum import Enum
from typing import Any, List, Optional, Tuple, NamedTuple, Sequence

from src.core.filesystems.base import FileSystem
from src.core.filesystems.index import FileSystemIndex
from src.core.media.base import ReadOnlyMedia

logger = logging.getLogger(__name__)


class CarvingMode(str, Enum):
    """Modes determining which storage ranges are subject to carving."""
    FS_AWARE = "FS_AWARE"                  # Unallocated + unaccounted space (default)
    UNALLOCATED_ONLY = "UNALLOCATED_ONLY"  # Only clusters marked free in allocation bitmap
    FULL_DISK = "FULL_DISK"                # Scan entire drive/partition


class CarvingRange(NamedTuple):
    """A continuous byte range for carving."""
    start_byte: int
    length_bytes: int


def _extract_allocated_bitmap_spans(
    fs: FileSystem,
    partition_offset: int,
    end_offset: int,
) -> List[Tuple[int, int]]:
    """Convert contiguous set bits (in-use clusters) of an exFAT AllocationBitmap to byte spans."""
    bpb = getattr(fs, "bpb", None)
    if not getattr(bpb, "is_exfat", False):
        return []
    bitmap = fs.allocation_bitmap()
    if not bitmap:
        return []
    cluster_size = int(getattr(bpb, "cluster_size", 0) or 0)
    data_start_offset = int(getattr(bpb, "data_start_offset", 0) or 0)
    if cluster_size <= 0:
        return []

    spans: List[Tuple[int, int]] = []
    heap_base = partition_offset + data_start_offset
    total_bits = len(bitmap) * 8
    run_start_byte: Optional[int] = None

    for byte_idx, val in enumerate(bitmap):
        if val == 0:
            if run_start_byte is not None:
                c_end = min(end_offset, heap_base + (byte_idx * 8) * cluster_size)
                if c_end > run_start_byte:
                    spans.append((run_start_byte, c_end - run_start_byte))
                run_start_byte = None
            continue
        if val == 0xFF:
            c_start = heap_base + (byte_idx * 8) * cluster_size
            if c_start >= end_offset:
                break
            if run_start_byte is None:
                run_start_byte = c_start
            continue
        for bit_off in range(8):
            c_idx = byte_idx * 8 + bit_off
            if c_idx >= total_bits:
                break
            c_start = heap_base + c_idx * cluster_size
            if c_start >= end_offset:
                break
            if val & (1 << bit_off):
                if run_start_byte is None:
                    run_start_byte = c_start
            elif run_start_byte is not None:
                spans.append((run_start_byte, c_start - run_start_byte))
                run_start_byte = None

    if run_start_byte is not None and run_start_byte < end_offset:
        spans.append((run_start_byte, end_offset - run_start_byte))
    return spans


def compute_carving_ranges(
    media: ReadOnlyMedia,
    fs: Optional[FileSystem] = None,
    index: Optional[FileSystemIndex] = None,
    mode: str = "FS_AWARE",
    partition_offset: int = 0,
    partition_size: Optional[int] = None,
    allocated_nodes: Optional[Sequence[Any]] = None,
) -> Tuple[List[Tuple[int, int]], str, List[str]]:
    """
    Compute byte spans `(start_byte, length_bytes)` to scan during file carving.

    Modes:
      - FS_AWARE (default): Scan unallocated space and space not attributed to known allocated files.
      - UNALLOCATED_ONLY: Scan only clusters marked free in the volume allocation map.
      - FULL_DISK: Scan all sectors from start to end without skipping.

    Returns:
      (ranges_list, effective_mode, notes_list)
    """
    total_size = partition_size or media.size
    end_offset = partition_offset + total_size
    notes: List[str] = []

    # Fallback to FULL_DISK if no filesystem or driver available
    if fs is None or not fs.is_mounted and fs.probe() <= 0.0:
        notes.append("No active filesystem detected on media; falling back to FULL_DISK carving.")
        return [(partition_offset, total_size)], "FULL_DISK", notes

    effective_mode = mode.upper()
    if effective_mode not in ("FS_AWARE", "UNALLOCATED_ONLY", "FULL_DISK"):
        effective_mode = "FS_AWARE"

    if effective_mode == "FULL_DISK":
        notes.append("FULL_DISK mode selected: scanning entire storage range.")
        return [(partition_offset, total_size)], "FULL_DISK", notes

    # 1. FS_AWARE: Invert allocated file runs into unaccounted gaps
    if effective_mode == "FS_AWARE":
        allocated_spans: List[Tuple[int, int]] = []

        if allocated_nodes is not None:
            for node in allocated_nodes:
                if getattr(getattr(node, "state", None), "value", str(getattr(node, "state", ""))) == "ALLOCATED":
                    for r in getattr(node, "data_runs", ()):
                        if r.length_bytes > 0 and not r.is_sparse:
                            allocated_spans.append((partition_offset + r.start_byte, r.length_bytes))
        elif index is not None:
            # Query all allocated nodes from SQLite index
            cur = index._conn.cursor()
            cur.execute("SELECT data_runs_json FROM nodes WHERE state = 'ALLOCATED';")
            import json
            for (runs_json,) in cur.fetchall():
                try:
                    runs = json.loads(runs_json)
                    for r in runs:
                        start = r.get("start_byte", 0)
                        length = r.get("length_bytes", 0)
                        if length > 0 and not r.get("is_sparse", False):
                            allocated_spans.append((partition_offset + start, length))
                except Exception:
                    continue
        else:
            # Fall back to iterating fs.walk() if index/allocated_nodes is not provided
            for node in fs.walk():
                if node.state.value == "ALLOCATED":
                    for r in node.data_runs:
                        if r.length_bytes > 0 and not r.is_sparse:
                            allocated_spans.append((partition_offset + r.start_byte, r.length_bytes))

        # Exclude in-use clusters from exFAT AllocationBitmap so fragmented files, live dirs,
        # and metadata clusters are never carved as free space.
        allocated_spans.extend(_extract_allocated_bitmap_spans(fs, partition_offset, end_offset))

        if not allocated_spans:
            notes.append("No allocated files found to exclude; scanning entire volume.")
            return [(partition_offset, total_size)], "FS_AWARE", notes

        # Merge overlapping/adjacent allocated spans
        allocated_spans.sort(key=lambda s: s[0])
        merged_allocated: List[Tuple[int, int]] = []
        for start, length in allocated_spans:
            if not merged_allocated:
                merged_allocated.append((start, length))
            else:
                prev_start, prev_len = merged_allocated[-1]
                prev_end = prev_start + prev_len
                if start <= prev_end:
                    new_end = max(prev_end, start + length)
                    merged_allocated[-1] = (prev_start, new_end - prev_start)
                else:
                    merged_allocated.append((start, length))

        # Invert merged allocated spans to produce unaccounted spans
        carve_ranges: List[Tuple[int, int]] = []
        curr = partition_offset

        for alloc_start, alloc_len in merged_allocated:
            alloc_start = max(partition_offset, min(alloc_start, end_offset))
            if alloc_start > curr:
                carve_ranges.append((curr, alloc_start - curr))
            curr = max(curr, alloc_start + alloc_len)

        if curr < end_offset:
            carve_ranges.append((curr, end_offset - curr))

        excluded_bytes = sum(l for _, l in merged_allocated)
        notes.append(
            f"FS_AWARE mode: excluded {excluded_bytes:,} bytes of known allocated files; "
            f"scanning {len(carve_ranges)} unallocated/unaccounted regions."
        )
        return carve_ranges, "FS_AWARE", notes

    # 2. UNALLOCATED_ONLY: Cluster bitmap inspection
    bitmap = fs.allocation_bitmap()
    cluster_size = getattr(getattr(fs, "boot", None), "cluster_size", None)
    if cluster_size is None:
        cluster_size = getattr(getattr(fs, "bpb", None), "cluster_size", 4096)

    if bitmap is None:
        notes.append("Allocation bitmap unavailable; falling back to FULL_DISK.")
        return [(partition_offset, total_size)], "FULL_DISK", notes

    bpb = getattr(fs, "bpb", None)
    data_start_offset = int(getattr(bpb, "data_start_offset", 0) or 0) if getattr(bpb, "is_exfat", False) else 0
    free_ranges: List[Tuple[int, int]] = []
    total_clusters = len(bitmap) * 8
    curr_free_start = None

    for c in range(total_clusters):
        byte_idx = c // 8
        bit_idx = c % 8
        is_allocated = bool(bitmap[byte_idx] & (1 << bit_idx))
        cluster_offset = partition_offset + data_start_offset + (c * cluster_size)
        if cluster_offset >= end_offset:
            break

        if not is_allocated:
            if curr_free_start is None:
                curr_free_start = cluster_offset
        else:
            if curr_free_start is not None:
                free_ranges.append((curr_free_start, cluster_offset - curr_free_start))
                curr_free_start = None

    if curr_free_start is not None and curr_free_start < end_offset:
        free_ranges.append((curr_free_start, end_offset - curr_free_start))

    notes.append(f"UNALLOCATED_ONLY mode: identified {len(free_ranges)} free cluster regions.")
    return free_ranges, "UNALLOCATED_ONLY", notes

