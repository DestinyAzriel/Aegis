"""
FAT table reader with cycle protection, 12/16/32-bit entry decoding,
and contiguous reconstruction for deleted files.
"""

import struct
from typing import List, Tuple
from src.core.filesystems.model import DataRun


def get_fat_entry(fat_bytes: bytes, cluster: int, fat_type: str) -> int:
    """Read next cluster value from FAT table."""
    if fat_type == "FAT12":
        byte_off = (cluster * 3) // 2
        if byte_off + 2 > len(fat_bytes):
            return 0x0FFF
        val = struct.unpack_from("<H", fat_bytes, byte_off)[0]
        return (val >> 4) if (cluster & 1) else (val & 0x0FFF)

    elif fat_type == "FAT16":
        byte_off = cluster * 2
        if byte_off + 2 > len(fat_bytes):
            return 0xFFFF
        return struct.unpack_from("<H", fat_bytes, byte_off)[0]

    elif fat_type in ("FAT32", "EXFAT"):
        byte_off = cluster * 4
        if byte_off + 4 > len(fat_bytes):
            return 0x0FFFFFFF
        return struct.unpack_from("<I", fat_bytes, byte_off)[0] & 0x0FFFFFFF

    return 0x0FFFFFFF


def is_eof_cluster(entry: int, fat_type: str) -> bool:
    """Check if cluster entry indicates End-of-Chain."""
    if fat_type == "FAT12":
        return entry >= 0x0FF8
    elif fat_type == "FAT16":
        return entry >= 0xFFF8
    return entry >= 0x0FFFFFF8


def walk_cluster_chain(
    fat_bytes: bytes,
    start_cluster: int,
    fat_type: str,
    max_clusters: int = 100000,
) -> List[int]:
    """
    Follow cluster chain in FAT table with cycle detection.
    """
    if start_cluster < 2:
        return []

    chain = [start_cluster]
    visited = {start_cluster}
    curr = start_cluster

    while len(chain) < max_clusters:
        next_clus = get_fat_entry(fat_bytes, curr, fat_type)
        if is_eof_cluster(next_clus, fat_type) or next_clus < 2:
            break
        if next_clus in visited:
            # Cycle detected
            break
        visited.add(next_clus)
        chain.append(next_clus)
        curr = next_clus

    return chain


def clusters_to_data_runs(
    clusters: List[int],
    cluster_size: int,
    data_start_offset: int,
    total_file_size: int,
) -> List[DataRun]:
    """
    Coalesce contiguous clusters into minimal DataRun spans.
    """
    if not clusters or total_file_size <= 0:
        return []

    runs: List[DataRun] = []
    curr_start_clus = clusters[0]
    curr_len_clus = 1

    for c in clusters[1:]:
        if c == curr_start_clus + curr_len_clus:
            curr_len_clus += 1
        else:
            byte_start = data_start_offset + ((curr_start_clus - 2) * cluster_size)
            byte_len = curr_len_clus * cluster_size
            runs.append(DataRun(start_byte=byte_start, length_bytes=byte_len))
            curr_start_clus = c
            curr_len_clus = 1

    byte_start = data_start_offset + ((curr_start_clus - 2) * cluster_size)
    byte_len = curr_len_clus * cluster_size
    runs.append(DataRun(start_byte=byte_start, length_bytes=byte_len))

    # Clamp total runs length to file size
    total_run_bytes = sum(r.length_bytes for r in runs)
    if total_run_bytes > total_file_size and runs:
        diff = total_run_bytes - total_file_size
        runs[-1].length_bytes = max(0, runs[-1].length_bytes - diff)

    return runs

