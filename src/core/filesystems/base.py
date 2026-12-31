"""
Abstract base class for all filesystem drivers in AegisRecover.
Enforces read-only access, streamed parsing, and unified node extraction.
"""

from abc import ABC, abstractmethod
from typing import Iterator, List, Optional, Dict, Any

from src.core.media.base import ReadOnlyMedia
from src.core.filesystems.model import FsNode, TimelineEvent


class FileSystem(ABC):
    """
    Forensic read-only filesystem abstraction.
    Reads exclusively from ReadOnlyMedia via sector-aligned offsets.
    """

    def __init__(self, media: ReadOnlyMedia, partition_offset: int = 0, partition_size: Optional[int] = None):
        self.media = media
        self.partition_offset = partition_offset
        self.partition_size = partition_size or (media.size - partition_offset)
        self.is_mounted = False

    @abstractmethod
    def probe(self) -> float:
        """
        Evaluate confidence score (0.0 to 1.0) that this filesystem matches the partition.
        Reads boot sector / superblock signatures.
        """
        ...

    @abstractmethod
    def mount(self) -> None:
        """
        Parse superblock/BPB, validate cluster parameters, and initialize structures.
        Raises ValueError or MediaError on invalid format.
        """
        ...

    @abstractmethod
    def walk(self) -> Iterator[FsNode]:
        """
        Stream all discovered nodes (allocated, deleted, orphan, special).
        Must be a generator to keep memory usage under the 1.5 GB limit.
        """
        ...

    @abstractmethod
    def get_node(self, node_id: str) -> Optional[FsNode]:
        """Fetch a specific node by its unique node_id."""
        ...

    @abstractmethod
    def children(self, parent_id: Optional[str] = None) -> List[FsNode]:
        """Fetch immediate children of a directory node (or root if None)."""
        ...

    def open_data(self, node: FsNode, chunk_size: int = 1048576) -> Iterator[bytes]:
        """
        Stream file content bytes for a node.
        Handles resident data buffers and non-resident data runs transparently.
        """
        # 1. Resident data
        if node.resident_data is not None:
            yield node.resident_data
            return

        # 2. Non-resident data runs
        for run in node.data_runs:
            if run.is_sparse or run.start_byte == 0:
                # Sparse zero-fill
                remaining = run.length_bytes
                while remaining > 0:
                    read_len = min(chunk_size, remaining)
                    yield bytes(read_len)
                    remaining -= read_len
            else:
                curr_offset = self.partition_offset + run.start_byte
                remaining = run.length_bytes
                while remaining > 0:
                    read_len = min(chunk_size, remaining)
                    chunk = self.media.read_at(curr_offset, read_len)
                    if not chunk:
                        break
                    yield chunk
                    curr_offset += len(chunk)
                    remaining -= len(chunk)

    @abstractmethod
    def allocation_bitmap(self) -> Optional[bytes]:
        """
        Return the cluster allocation bitmap if available.
        Bit 0 = free/unallocated, Bit 1 = allocated.
        """
        ...

    def timeline_events(self) -> Iterator[TimelineEvent]:
        """
        Stream forensic timeline events (e.g. from USN Journal, LogFile, or directory events).
        Default returns an empty iterator if unsupported by the filesystem.
        """
        return iter(())

