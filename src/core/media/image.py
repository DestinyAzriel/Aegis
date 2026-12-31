"""
Raw disk image ReadOnlyMedia implementation (.dd, .raw, .img, .bin).
"""

import os
from pathlib import Path
from typing import Dict, Any, Optional

from src.core.media.base import ReadOnlyMedia
from src.core.media.errors import DeviceNotFound, AccessDenied


class RawImageMedia(ReadOnlyMedia):
    """
    Read-only media backed by a flat disk image file (>4GB supported).
    Opens file strictly with O_RDONLY and supports arbitrary sector boundaries.
    """

    def __init__(
        self,
        image_path: str,
        sector_size: int = 512,
        physical_sector_size: int = 512,
        identity: Optional[Dict[str, Any]] = None
    ):
        super().__init__()
        self._path = str(Path(image_path).resolve())
        if not os.path.exists(self._path):
            raise DeviceNotFound(self._path)

        flags = os.O_RDONLY
        if hasattr(os, "O_BINARY"):
            flags |= os.O_BINARY

        try:
            self._fd = os.open(self._path, flags)
        except PermissionError:
            raise AccessDenied(self._path)
        except FileNotFoundError:
            raise DeviceNotFound(self._path)

        st = os.fstat(self._fd)
        self._size = st.st_size
        self._sector_size = sector_size
        self._physical_sector_size = physical_sector_size
        self._identity = identity or {
            "path": self._path,
            "filename": os.path.basename(self._path),
            "size": self._size,
            "type": "RAW_IMAGE"
        }

    @property
    def size(self) -> int:
        return self._size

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
        if self._fd is None:
            raise RuntimeError("Media file descriptor is closed.")

        with self._lock:
            # Handle potential short reads in a loop
            os.lseek(self._fd, aligned_offset, os.SEEK_SET)
            chunks = []
            remaining = aligned_length
            while remaining > 0:
                chunk = os.read(self._fd, remaining)
                if not chunk:
                    break
                chunks.append(chunk)
                remaining -= len(chunk)

            return b"".join(chunks)

    def close(self) -> None:
        super().close()
        with self._lock:
            if self._fd is not None:
                try:
                    os.close(self._fd)
                except OSError:
                    pass
                self._fd = None
