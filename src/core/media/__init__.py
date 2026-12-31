"""
AegisRecover read-only media access layer.

Import `open_media` to open any source media safely.
All reads are sector-aligned and read-only. Write operations raise AttributeError.
"""

from src.core.media.base import ReadOnlyMedia
from src.core.media.factory import open_media
from src.core.media.memory import MemoryMedia
from src.core.media.image import RawImageMedia
from src.core.media.segmented import SegmentedRawMedia
from src.core.media.errors import (
    MediaError,
    NotSupportedYet,
    AccessDenied,
    DeviceNotFound,
    DeviceDisconnected,
    DeviceTimeoutError,
    GeometryUnavailable,
    AlignmentError,
    ReadFault,
)

__all__ = [
    "ReadOnlyMedia",
    "open_media",
    "MemoryMedia",
    "RawImageMedia",
    "SegmentedRawMedia",
    "MediaError",
    "NotSupportedYet",
    "AccessDenied",
    "DeviceNotFound",
    "DeviceDisconnected",
    "DeviceTimeoutError",
    "GeometryUnavailable",
    "AlignmentError",
    "ReadFault",
]

