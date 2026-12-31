"""
Bifragment File Reassembly and Gap Carving.

Searches for orphaned trailing fragments across non-contiguous storage allocations
using sector/cluster-aligned gap offset iteration and decoder-in-the-loop validation
(Pillow for JPEG/PNG, zipfile for ZIP/OOXML).
"""

from __future__ import annotations

import io
import struct
import zlib
import zipfile
from typing import Tuple, Optional, Generator, Set
from pathlib import Path

from src.core.media.base import ReadOnlyMedia
from src.core.carving.formats.jpeg import validate_jpeg
from src.core.carving.formats.png import validate_png
from src.core.carving.formats.zip_ooxml import validate_zip

try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False


def _iter_candidate_gap_offsets(max_offset: int, cluster_step: int = 4096, sector_step: int = 512) -> Generator[int, None, None]:
    """
    Yield candidate gap start offsets:
    1. gap = 0 (contiguous control)
    2. sector-aligned (512B) for small gaps up to 64 KB
    3. cluster-aligned (4096B) across the entire search window
    """
    yield 0
    seen: Set[int] = {0}

    # Small gaps: sector-aligned (FAT12/16/unaligned sectors)
    limit_sector = min(max_offset, 65536)
    for off in range(sector_step, limit_sector, sector_step):
        seen.add(off)
        yield off

    # Large gaps: cluster-aligned (standard NTFS/FAT32/exFAT clusters)
    for off in range(cluster_step, max_offset, cluster_step):
        if off not in seen:
            seen.add(off)
            yield off


class BifragmentCarver:
    """
    Reassembles two-fragment split files across non-contiguous allocation gaps.
    Evaluates candidate second-fragment offsets using native decoder validation.
    """

    def __init__(
        self,
        search_window_bytes: int = 2 * 1024 * 1024,
        use_classifier_prior: bool = False,
        cluster_step: int = 4096,
        sector_step: int = 512,
    ):
        self.search_window_bytes = search_window_bytes
        self.use_classifier_prior = use_classifier_prior
        self.cluster_step = cluster_step
        self.sector_step = sector_step
        self._classifier = None

        if self.use_classifier_prior:
            try:
                from src.ai.classifier import ClassifierModel
                self._classifier = ClassifierModel()
            except Exception:
                self._classifier = None

    def try_reassemble_jpeg(
        self,
        head_data: bytes,
        media: ReadOnlyMedia,
        head_end_media_offset: int,
    ) -> Tuple[bool, Optional[bytes], int, int]:
        """
        Attempt to locate an orphaned JPEG tail containing EOI (0xFFD9) and
        validate reassembled image with Pillow decoder-in-the-loop.
        Returns: (success, reassembled_bytes, tail_offset, tail_len)
        """
        if len(head_data) < 16 or not head_data.startswith(b"\xFF\xD8"):
            return False, None, 0, 0

        window_size = min(self.search_window_bytes, media.size - head_end_media_offset)
        if window_size <= 0:
            return False, None, 0, 0

        window_data = media.read_at(head_end_media_offset, window_size)

        # Collect EOI positions (up to 128 candidates across the search window)
        eoi_positions = []
        search_pos = 0
        while len(eoi_positions) < 128:
            idx = window_data.find(b"\xFF\xD9", search_pos)
            if idx == -1:
                break
            eoi_positions.append(idx + 2)
            search_pos = idx + 2

        for end_pos in eoi_positions:
            for gap_off in _iter_candidate_gap_offsets(end_pos - 4, self.cluster_step, self.sector_step):
                frag2 = window_data[gap_off:end_pos]
                if len(frag2) < 4:
                    continue

                # A valid tail fragment should not start with a new SOI marker
                if frag2.startswith(b"\xFF\xD8"):
                    continue

                candidate = head_data + frag2

                if HAS_PIL:
                    try:
                        with Image.open(io.BytesIO(candidate)) as img:
                            img.verify()
                        # Verify with raster load for complete decode
                        with Image.open(io.BytesIO(candidate)) as img:
                            img.load()
                        return True, candidate, head_end_media_offset + gap_off, len(frag2)
                    except Exception:
                        pass
                else:
                    val = validate_jpeg(candidate)
                    if val.complete and not val.truncated:
                        return True, candidate, head_end_media_offset + gap_off, len(frag2)

        return False, None, 0, 0

    def try_reassemble_png(
        self,
        head_data: bytes,
        media: ReadOnlyMedia,
        head_end_media_offset: int,
    ) -> Tuple[bool, Optional[bytes], int, int]:
        """
        Attempt to locate an orphaned PNG tail containing IEND and
        validate reassembled PNG with Pillow decoder-in-the-loop.
        """
        if len(head_data) < 16 or not head_data.startswith(b"\x89PNG\r\n\x1a\n"):
            return False, None, 0, 0

        window_size = min(self.search_window_bytes, media.size - head_end_media_offset)
        if window_size <= 0:
            return False, None, 0, 0

        window_data = media.read_at(head_end_media_offset, window_size)
        iend_sig = b"IEND\xAE\x42\x60\x82"

        iend_positions = []
        search_pos = 0
        while len(iend_positions) < 128:
            idx = window_data.find(iend_sig, search_pos)
            if idx == -1:
                break
            iend_positions.append(idx + len(iend_sig))
            search_pos = idx + len(iend_sig)

        for end_pos in iend_positions:
            for gap_off in _iter_candidate_gap_offsets(end_pos - 12, self.cluster_step, self.sector_step):
                frag2 = window_data[gap_off:end_pos]
                if len(frag2) < 12:
                    continue

                # Tail fragment should not start with a new PNG header
                if frag2.startswith(b"\x89PNG"):
                    continue

                candidate = head_data + frag2

                if HAS_PIL:
                    try:
                        with Image.open(io.BytesIO(candidate)) as img:
                            img.verify()
                        with Image.open(io.BytesIO(candidate)) as img:
                            img.load()
                        return True, candidate, head_end_media_offset + gap_off, len(frag2)
                    except Exception:
                        pass
                else:
                    val = validate_png(candidate)
                    if val.complete and not val.truncated:
                        return True, candidate, head_end_media_offset + gap_off, len(frag2)

        return False, None, 0, 0

    def try_reassemble_zip(
        self,
        head_data: bytes,
        media: ReadOnlyMedia,
        head_end_media_offset: int,
    ) -> Tuple[bool, Optional[bytes], int, int]:
        """
        Attempt to locate an orphaned ZIP tail containing EOCD (PK\x05\x06) and
        validate reassembled ZIP archive with zipfile.
        """
        if len(head_data) < 30 or not head_data.startswith(b"PK\x03\x04"):
            return False, None, 0, 0

        window_size = min(self.search_window_bytes, media.size - head_end_media_offset)
        if window_size <= 0:
            return False, None, 0, 0

        window_data = media.read_at(head_end_media_offset, window_size)
        eocd_sig = b"PK\x05\x06"

        eocd_positions = []
        search_pos = len(window_data) - 22
        while search_pos >= 0 and len(eocd_positions) < 128:
            idx = window_data.rfind(eocd_sig, 0, search_pos + 4)
            if idx == -1:
                break
            eocd_positions.append(idx + 22)
            search_pos = idx - 1

        for end_pos in eocd_positions:
            for gap_off in _iter_candidate_gap_offsets(end_pos - 22, self.cluster_step, self.sector_step):
                frag2 = window_data[gap_off:end_pos]
                if len(frag2) < 22:
                    continue

                candidate = head_data + frag2
                try:
                    with zipfile.ZipFile(io.BytesIO(candidate)) as zf:
                        if zf.testzip() is None:
                            return True, candidate, head_end_media_offset + gap_off, len(frag2)
                except Exception:
                    pass

        return False, None, 0, 0
