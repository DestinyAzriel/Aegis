"""
Unified VirtualFileSystem data model for AegisRecover.
Defines nodes, data runs, timestamps, and forensic recoverability classes.
"""

from enum import Enum
from typing import List, Optional, Dict, Any, Tuple
from pydantic import BaseModel, Field


class NodeKind(str, Enum):
    FILE = "FILE"
    DIRECTORY = "DIRECTORY"
    SYMLINK = "SYMLINK"
    STREAM_ADS = "STREAM_ADS"
    SPECIAL = "SPECIAL"


class NodeState(str, Enum):
    ALLOCATED = "ALLOCATED"
    DELETED = "DELETED"
    ORPHAN = "ORPHAN"
    CORRUPTED = "CORRUPTED"


class Recoverability(str, Enum):
    INTACT = "INTACT"                # All clusters unallocated and un-overwritten
    PARTIAL = "PARTIAL"              # Some clusters reallocated/overwritten
    METADATA_ONLY = "METADATA_ONLY"  # Entry known, data runs absent or 100% reallocated
    LIKELY_ERASED = "LIKELY_ERASED"  # TRIM detected, unmapped runs, or SSD zero-fill


class DataRun(BaseModel):
    """A contiguous or sparse slice of storage clusters/bytes."""
    start_byte: int = 0
    length_bytes: int = 0
    is_sparse: bool = False

    def to_tuple(self) -> Tuple[int, int, bool]:
        return (self.start_byte, self.length_bytes, self.is_sparse)


class FsTimestamps(BaseModel):
    """
    Forensic timestamps in ISO 8601 UTC format.
    Notes source attribute ($SI vs $FN for NTFS, 2s resolution for FAT).
    """
    created: Optional[str] = None
    modified: Optional[str] = None
    accessed: Optional[str] = None
    changed: Optional[str] = None
    source_attribute: str = "DEFAULT"


class FsNode(BaseModel):
    """
    Universal filesystem node representation across NTFS, FAT, exFAT, etc.
    """
    node_id: str
    parent_id: Optional[str] = None
    name: str
    full_path: str = ""
    kind: NodeKind = NodeKind.FILE
    state: NodeState = NodeState.ALLOCATED
    size_bytes: int = 0
    timestamps: FsTimestamps = Field(default_factory=FsTimestamps)
    data_runs: List[DataRun] = Field(default_factory=list)
    resident_data: Optional[bytes] = None
    attributes: Dict[str, Any] = Field(default_factory=dict)
    fs_type: str = "UNKNOWN"
    source_record_id: int = 0
    recoverability: Recoverability = Recoverability.INTACT
    notes: List[str] = Field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dict, omitting large raw byte buffers for JSON telemetry."""
        d = self.model_dump()
        if d.get("resident_data") is not None:
            d["resident_data_len"] = len(d["resident_data"])
            del d["resident_data"]
        return d


class TimelineEvent(BaseModel):
    """Timeline entry derived from USN journal, LogFile, or directory timestamp changes."""
    timestamp: str
    event_type: str
    node_id: str
    path: str
    reason: str
    details: Dict[str, Any] = Field(default_factory=dict)

