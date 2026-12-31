"""
VMware VMDK virtual disk format ReadOnlyMedia registry stub.
"""

from typing import Dict, Any
from src.core.media.base import ReadOnlyMedia
from src.core.media.errors import NotSupportedYet


class VMDKMedia(ReadOnlyMedia):
    """
    VMware VMDK virtual disk format interface.
    Raises NotSupportedYet until full VMDK integration is scheduled.
    """

    def __init__(self, path: str, **kwargs):
        super().__init__()
        raise NotSupportedYet("VMDK / VMware virtual disk format")

    @property
    def size(self) -> int:
        return 0

    @property
    def sector_size(self) -> int:
        return 512

    @property
    def physical_sector_size(self) -> int:
        return 4096

    @property
    def identity(self) -> Dict[str, Any]:
        return {}

    @property
    def is_physical(self) -> bool:
        return False

    def _read_aligned(self, aligned_offset: int, aligned_length: int) -> bytes:
        return b""

    def close(self) -> None:
        super().close()

