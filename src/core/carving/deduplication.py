"""
Deduplication engine linking carved hits with filesystem-discovered artifacts.
"""

from __future__ import annotations

from typing import Dict, Optional, Set
from src.core.filesystems.index import FileSystemIndex


class CarvingDeduplicator:
    """
    Tracks hashes of files discovered by the filesystem layer to prevent
    duplicate presentation of carved artifacts.
    """

    def __init__(self, index: Optional[FileSystemIndex] = None) -> None:
        self._sha256_to_node_id: Dict[str, str] = {}
        self._linked_count: int = 0
        if index is not None:
            self._load_from_index(index)

    def _load_from_index(self, index: FileSystemIndex) -> None:
        """Load known pre-calculated SHA-256 hashes from nodes table."""
        try:
            cur = index._conn.cursor()
            cur.execute("SELECT node_id, attributes_json FROM nodes;")
            import json
            for node_id, attrs_json in cur.fetchall():
                try:
                    attrs = json.loads(attrs_json)
                    h = attrs.get("sha256")
                    if h:
                        self._sha256_to_node_id[h.lower()] = node_id
                except Exception:
                    continue
        except Exception:
            pass

    def register_known_file(self, sha256: str, node_id: str) -> None:
        """Register a known filesystem file hash."""
        if sha256 and node_id:
            self._sha256_to_node_id[sha256.lower()] = node_id

    def check_duplicate(self, sha256: str) -> Optional[str]:
        """
        Check if a carved file SHA-256 matches a known filesystem file.
        Returns linked_node_id if matched, or None.
        """
        if not sha256:
            return None
        node_id = self._sha256_to_node_id.get(sha256.lower())
        if node_id:
            self._linked_count += 1
            return node_id
        return None

    def find_matching_node_id(self, sha256: str) -> Optional[str]:
        """Alias used by CarvingEngine to link carved hits against known nodes."""
        return self.check_duplicate(sha256)

    @property
    def linked_count(self) -> int:
        return self._linked_count

