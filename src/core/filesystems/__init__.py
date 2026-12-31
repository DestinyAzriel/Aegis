"""
AegisRecover Filesystem Recovery Package.
Provides unified, forensic-grade, read-only parsing for NTFS, FAT12/16/32, exFAT,
with persistent SQLite indexing and carver coordination.
"""

from src.core.filesystems.model import (
    FsNode,
    NodeKind,
    NodeState,
    Recoverability,
    DataRun,
    FsTimestamps,
    TimelineEvent,
)
from src.core.filesystems.base import FileSystem
from src.core.filesystems.detect import detect_filesystem
from src.core.filesystems.index import FileSystemIndex

__all__ = [
    "FsNode",
    "NodeKind",
    "NodeState",
    "Recoverability",
    "DataRun",
    "FsTimestamps",
    "TimelineEvent",
    "FileSystem",
    "detect_filesystem",
    "FileSystemIndex",
]

