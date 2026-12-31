"""
NTFS filesystem recovery engine.
"""

from src.core.filesystems.ntfs.parser import NtfsFileSystem
from src.core.filesystems.ntfs.boot import NtfsBootSector
from src.core.filesystems.ntfs.mft import parse_mft_record, apply_fixups
from src.core.filesystems.ntfs.runlist import decode_runlist

__all__ = [
    "NtfsFileSystem",
    "NtfsBootSector",
    "parse_mft_record",
    "apply_fixups",
    "decode_runlist",
]

