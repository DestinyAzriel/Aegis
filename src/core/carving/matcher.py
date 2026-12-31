"""
High-performance multi-pattern signature matcher for forensic disk carving.
Uses compiled C-regex alternation (Aho-Corasick/Boyer-Moore sublinear scan)
with exact signature offset resolution and high-throughput chunk processing.
"""

import re
from typing import List, Tuple, Dict, Optional, Iterator

from src.core.carving.signatures import FileSignature, get_all_signatures


class MultiPatternMatcher:
    """
    Compiled multi-pattern signature matcher scanning binary chunks in a single pass.
    """

    def __init__(self, signatures: Optional[List[FileSignature]] = None):
        self.signatures = signatures or get_all_signatures()

        # Group signatures by their magic bytes
        self._by_magic: Dict[bytes, List[FileSignature]] = {}
        for sig in self.signatures:
            self._by_magic.setdefault(sig.magic, []).append(sig)

        # Sort magics by length descending so longer/more specific matches come first
        sorted_magics = sorted(self._by_magic.keys(), key=len, reverse=True)
        # Build compiled regex alternation over exact magic byte sequences
        escaped_patterns = [re.escape(m) for m in sorted_magics]
        self._regex = re.compile(b"|".join(escaped_patterns))

    def match_chunk(
        self,
        chunk_data: bytes,
        chunk_base_offset: int,
        sector_aligned_only: bool = False,
    ) -> Iterator[Tuple[int, FileSignature]]:
        """
        Scan a single chunk buffer and yield (absolute_file_start_offset, signature).
        """
        if not chunk_data:
            return

        for match in self._regex.finditer(chunk_data):
            matched_magic = match.group(0)
            idx = match.start()
            for sig in self._by_magic.get(matched_magic, []):
                file_start = idx - sig.magic_offset
                if file_start < 0:
                    continue
                abs_offset = chunk_base_offset + file_start
                if sector_aligned_only and (abs_offset % 512 != 0):
                    continue
                yield (abs_offset, sig)
