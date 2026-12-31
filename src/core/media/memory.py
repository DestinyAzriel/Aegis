"""
In-memory ReadOnlyMedia implementation for testing and isolated parsing.
"""

from typing import Dict, Any, Union
from src.core.media.base import ReadOnlyMedia


class MemoryMedia(ReadOnlyMedia):
    """
    In-memory ReadOnlyMedia implementation backed by bytes or bytearray.
    Guarantees zero writes and simulates sector alignment.
    """

    def __init__(
        self,
        data: Union[bytes, bytearray],
        sector_size: int = 512,
        physical_sector_size: int = 512,
        identity: Dict[str, Any] = None
    ):
        super().__init__()
        # Store as immutable bytes
        self._data = bytes(data)
        self._sector_size = sector_size
        self._physical_sector_size = physical_sector_size
        self._identity = identity or {
            "path": "<memory>",
            "model": "RAM-Drive-Virtual",
            "serial": "MEM-0000",
            "type": "MEMORY"
        }

    @property
    def size(self) -> int:
        return len(self._data)

    @property
    def sector_size(self) -> int:
        return self._sector_size

    @property
    def physical_sector_size(self) -> int:
        return self._physical_sector_size

    @property
    def identity(self) -> Dict[str, Any]:
        return dict(self._identity)

    @property
    def is_physical(self) -> bool:
        return False

    def _read_aligned(self, aligned_offset: int, aligned_length: int) -> bytes:
        if aligned_offset >= len(self._data):
            return b""
        end = min(aligned_offset + aligned_length, len(self._data))
        return self._data[aligned_offset:end]

    def close(self) -> None:
        super().close()
        self._data = b""
