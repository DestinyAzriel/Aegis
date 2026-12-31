"""
Recoverability classifier for AegisRecover filesystem nodes.

Given a node's data runs and the volume's allocation bitmap (FAT table or NTFS $Bitmap),
compute whether the data can be fully, partially, or not at all recovered.

This module has no I/O; it operates entirely on pre-read byte buffers.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

from src.core.filesystems.model import DataRun, FsNode, Recoverability


def _bit_is_set(bitmap: bytes, bit_index: int) -> bool:
    """Return True if the given bit is set in the bitmap byte array."""
    byte_idx = bit_index // 8
    bit_off = bit_index % 8
    if byte_idx >= len(bitmap):
        return False
    return bool(bitmap[byte_idx] & (1 << bit_off))


def compute_recoverability(
    node: FsNode,
    bitmap: Optional[bytes],
    cluster_size: int,
    volume_offset: int = 0,
    is_ssd_hint: bool = False,
    data_start_offset: int = 0,
) -> Tuple[Recoverability, float, List[str]]:
    """
    Classify how recoverable a deleted/orphan node is.

    Parameters
    ----------
    node:               The FsNode to evaluate.
    bitmap:             Volume allocation bitmap (NTFS $Bitmap or exFAT allocation map).
                        Each bit = 1 means the cluster is ALLOCATED (in use by another file).
    cluster_size:       Bytes per cluster (used to convert byte offsets to cluster indices).
    volume_offset:      Byte offset of the volume start within the media image (partition offset).
    is_ssd_hint:        Caller may set True when TRIM commands are plausible (SSD target).
    data_start_offset:  Byte offset from volume start to cluster heap / bit 0 (e.g. exFAT ClusterHeapOffset).

    Returns
    -------
    (Recoverability, overwritten_fraction, notes)
    - overwritten_fraction: 0.0 = all free, 1.0 = fully overwritten.
    - notes: Plain-language reasons suitable for the Simple Mode UI.
    """
    notes: List[str] = []

    # Allocated nodes are fully intact by definition — no analysis needed.
    if node.state.value == "ALLOCATED":
        return Recoverability.INTACT, 0.0, notes

    # No data runs at all → metadata only
    if not node.data_runs:
        if is_ssd_hint:
            notes.append(
                "No data location recorded and this may be an SSD — TRIM may have wiped the data."
            )
            return Recoverability.LIKELY_ERASED, 1.0, notes
        notes.append("No data location recorded; only the filename and size are known.")
        return Recoverability.METADATA_ONLY, 1.0, notes

    # All-sparse / zero-start runs suggest TRIM zeroing
    all_sparse = all(r.is_sparse or r.start_byte == 0 for r in node.data_runs)
    if all_sparse:
        notes.append(
            "All data regions appear zeroed or sparse — drive may have been TRIM-wiped."
        )
        return Recoverability.LIKELY_ERASED, 1.0, notes

    if bitmap is None or cluster_size <= 0:
        # Cannot check bitmap; assume intact (optimistic default)
        notes.append("Allocation bitmap not available; recoverability assumed intact.")
        return Recoverability.INTACT, 0.0, notes

    total_clusters = 0
    reallocated_clusters = 0

    for run in node.data_runs:
        if run.is_sparse or run.start_byte == 0:
            continue
        # Convert absolute byte offset to cluster/bit index within the allocation bitmap
        offset_in_heap = run.start_byte - volume_offset - data_start_offset
        if offset_in_heap < 0:
            continue
        start_cluster = offset_in_heap // cluster_size
        num_clusters = max(1, (run.length_bytes + cluster_size - 1) // cluster_size)

        for c in range(start_cluster, start_cluster + num_clusters):
            total_clusters += 1
            if _bit_is_set(bitmap, c):
                reallocated_clusters += 1

    if total_clusters == 0:
        notes.append("No addressable clusters; data cannot be located.")
        return Recoverability.METADATA_ONLY, 1.0, notes

    fraction = reallocated_clusters / total_clusters

    if fraction == 0.0:
        if is_ssd_hint:
            notes.append(
                "Clusters appear free, but SSD TRIM may have silently erased the data."
            )
            return Recoverability.LIKELY_ERASED, 0.0, notes
        return Recoverability.INTACT, 0.0, notes

    if fraction >= 1.0:
        notes.append(
            f"All {total_clusters} clusters have been reallocated to other files."
            " Recovery is very unlikely."
        )
        return Recoverability.METADATA_ONLY, 1.0, notes

    notes.append(
        f"{reallocated_clusters} of {total_clusters} clusters ({fraction:.0%}) have been"
        " overwritten by new data. Only the remaining sectors may be recoverable."
    )
    return Recoverability.PARTIAL, fraction, notes

