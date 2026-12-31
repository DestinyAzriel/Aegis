"""
NTFS data runlist decoder with signed relative offsets, sparse run handling,
and boundary validation against volume capacity.
"""

from typing import List, Tuple, Optional
from src.core.filesystems.model import DataRun


def decode_runlist(
    data: bytes,
    cluster_size: int,
    volume_size: Optional[int] = None,
    max_runs: int = 20000,
) -> List[DataRun]:
    """
    Decode an NTFS compressed runlist into a list of DataRun objects.
    Enforces loop protection and volume boundary checks.
    """
    runs: List[DataRun] = []
    i = 0
    prev_lcn = 0
    visited_states = set()

    while i < len(data) and data[i] != 0 and len(runs) < max_runs:
        header = data[i]
        i += 1
        len_size = header & 0x0F
        off_size = (header >> 4) & 0x0F

        if i + len_size + off_size > len(data):
            break

        # Run length in clusters
        run_len_clusters = int.from_bytes(data[i : i + len_size], "little")
        i += len_size

        if off_size == 0:
            # Sparse run (unallocated space inside file)
            runs.append(DataRun(
                start_byte=0,
                length_bytes=run_len_clusters * cluster_size,
                is_sparse=True,
            ))
            continue

        # Signed relative offset in clusters
        run_off_clusters = int.from_bytes(data[i : i + off_size], "little", signed=True)
        i += off_size

        current_lcn = prev_lcn + run_off_clusters
        prev_lcn = current_lcn

        # Loop detection
        state_key = (current_lcn, run_len_clusters)
        if state_key in visited_states:
            # Cycle detected in runlist, truncate and stop
            break
        visited_states.add(state_key)

        start_byte = current_lcn * cluster_size
        length_bytes = run_len_clusters * cluster_size

        # Boundary check against volume size
        if volume_size and (start_byte + length_bytes > volume_size or start_byte < 0):
            # Run extends beyond physical volume; mark invalid or clamp
            if start_byte < volume_size:
                length_bytes = max(0, volume_size - start_byte)
                runs.append(DataRun(
                    start_byte=start_byte,
                    length_bytes=length_bytes,
                    is_sparse=False,
                ))
            break

        runs.append(DataRun(
            start_byte=start_byte,
            length_bytes=length_bytes,
            is_sparse=False,
        ))

    return runs

