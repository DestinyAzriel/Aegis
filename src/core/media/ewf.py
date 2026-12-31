"""
Expert Witness Format (E01 / EWF) ReadOnlyMedia registry stub.
"""

from typing import Dict, Any, Optional
from src.core.media.base import ReadOnlyMedia
from src.core.media.errors import NotSupportedYet


class EWFMedia(ReadOnlyMedia):
    """
    Forensic E01/EWF container format interface.
    Raises NotSupportedYet until full libewf integration is scheduled.
    """

    def __init__(self, path: str, **kwargs):
        super().__init__()
        raise NotSupportedYet("E01 / Expert Witness Format (EWF)")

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
