"""
Segmented raw image ReadOnlyMedia implementation (.001, .002, etc.).
"""

import os
import re
from pathlib import Path
from typing import Dict, Any, List, Tuple, Optional

from src.core.media.base import ReadOnlyMedia
from src.core.media.image import RawImageMedia
from src.core.media.errors import DeviceNotFound


class SegmentedRawMedia(ReadOnlyMedia):
    """
    Transparent concatenation of split raw image segments (.001, .002, ...).
    Presents a seamless flat logical address space across multiple files.
    """

    def __init__(
        self,
        first_segment_path: str,
        sector_size: int = 512,
        physical_sector_size: int = 512,
        identity: Optional[Dict[str, Any]] = None
    ):
        super().__init__()
        first_path = Path(first_segment_path).resolve()
        if not first_path.exists():
            raise DeviceNotFound(str(first_path))

        self._segments: List[RawImageMedia] = []
        self._segment_bounds: List[Tuple[int, int, RawImageMedia]] = []
        self._sector_size = sector_size
        self._physical_sector_size = physical_sector_size

        # Discover all contiguous segments starting from .001
        self._discover_segments(first_path)

        total_size = sum(seg.size for seg in self._segments)
        self._size = total_size

        self._identity = identity or {
            "path": str(first_path),
            "first_segment": first_path.name,
            "segment_count": len(self._segments),
            "total_size": self._size,
            "type": "SEGMENTED_RAW"
        }

    def _discover_segments(self, first_path: Path) -> None:
        """Find all sequential numeric segments (.001, .002, etc.)."""
        parent = first_path.parent
        match = re.match(r"^(.*?)\.(\d{3,})$", first_path.name)
        if not match:
            # Single file with .001-style naming not detected, treat as single segment
            seg_media = RawImageMedia(str(first_path), self._sector_size, self._physical_sector_size)
            self._segments.append(seg_media)
            self._segment_bounds.append((0, seg_media.size, seg_media))
            return

        base_name, num_str = match.groups()
        num_len = len(num_str)
        curr_num = int(num_str)

        curr_offset = 0
        while True:
            seg_filename = f"{base_name}.{curr_num:0{num_len}d}"
            seg_path = parent / seg_filename
            if not seg_path.exists():
                break

            seg_media = RawImageMedia(str(seg_path), self._sector_size, self._physical_sector_size)
            self._segments.append(seg_media)
            seg_size = seg_media.size
            self._segment_bounds.append((curr_offset, curr_offset + seg_size, seg_media))
            curr_offset += seg_size
            curr_num += 1

    @property
    def size(self) -> int:
        return self._size

    @property
    def sector_size(self) -> int:
        return self._sector_size

    @property
    def physical_sector_size(self) -> int:
        return self._physical_sector_size

    @property
    def identity(self) -> Dict[str, Any]:
        return dict(self._identity)

    @property
    def is_physical(self) -> bool:
        return False

    def _read_aligned(self, aligned_offset: int, aligned_length: int) -> bytes:
        if aligned_offset >= self._size:
            return b""

        end_offset = min(aligned_offset + aligned_length, self._size)
        result = bytearray()

        curr_pos = aligned_offset
        for seg_start, seg_end, seg_media in self._segment_bounds:
            if curr_pos >= end_offset:
                break
            if curr_pos >= seg_end:
                continue
            if end_offset <= seg_start:
                break

            # Overlap with this segment
            local_start = curr_pos - seg_start
            local_read_len = min(end_offset - curr_pos, seg_end - curr_pos)
            chunk = seg_media.read_at(local_start, local_read_len)
            result.extend(chunk)
            curr_pos += len(chunk)
            if len(chunk) < local_read_len:
                # Early segment termination
                break

        return bytes(result)

    def close(self) -> None:
        super().close()
        for seg in self._segments:
            seg.close()
        self._segments.clear()
        self._segment_bounds.clear()
