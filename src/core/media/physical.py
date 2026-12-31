"""
PhysicalDriveMedia implementation for raw disk block devices.
Direct unbuffered I/O (FILE_FLAG_NO_BUFFERING), geometry detection (512e vs 4Kn),
aligned buffer allocation, and bad-sector fault isolation.
"""

import sys
import os
import ctypes
from typing import Dict, Any, Optional, Tuple

from src.core.media.base import ReadOnlyMedia
from src.core.media.errors import (
    AccessDenied,
    DeviceNotFound,
    DeviceDisconnected,
    DeviceTimeoutError,
    GeometryUnavailable,
)

# Win32 Constants
GENERIC_READ = 0x80000000
FILE_SHARE_READ = 0x00000001
FILE_SHARE_WRITE = 0x00000002
OPEN_EXISTING = 3
FILE_FLAG_NO_BUFFERING = 0x20000000
FILE_FLAG_RANDOM_ACCESS = 0x10000000
INVALID_HANDLE_VALUE = -1

# IOCTL codes
IOCTL_DISK_GET_DRIVE_GEOMETRY_EX = 0x000700A0
IOCTL_STORAGE_QUERY_PROPERTY = 0x002D1400

# Error codes
ERROR_CRC = 23
ERROR_SECTOR_NOT_FOUND = 27
ERROR_READ_FAULT = 30
ERROR_IO_DEVICE = 1117

# Disconnection / device removal error codes (USB pull / bus disconnect)
ERROR_NOT_READY = 21
ERROR_BAD_COMMAND = 22
ERROR_GEN_FAILURE = 31
ERROR_DEV_NOT_EXIST = 55
ERROR_NO_SUCH_DEVICE = 433
ERROR_DEVICE_NOT_CONNECTED = 1167
ERROR_UNRECOGNIZED_MEDIA = 1785

WIN32_DISCONNECT_ERRORS = {
    ERROR_NOT_READY,
    ERROR_BAD_COMMAND,
    ERROR_GEN_FAILURE,
    ERROR_DEV_NOT_EXIST,
    ERROR_NO_SUCH_DEVICE,
    ERROR_DEVICE_NOT_CONNECTED,
    ERROR_UNRECOGNIZED_MEDIA,
}

# Firmware freeze / controller timeout error codes
ERROR_SEM_TIMEOUT = 121
ERROR_TIMEOUT = 1460
ERROR_DEVICE_REINITIALIZATION_NEEDED = 1164

WIN32_TIMEOUT_ERRORS = {
    ERROR_SEM_TIMEOUT,
    ERROR_TIMEOUT,
    ERROR_DEVICE_REINITIALIZATION_NEEDED,
}




class DISK_GEOMETRY(ctypes.Structure):
    _fields_ = [
        ("Cylinders", ctypes.c_int64),
        ("MediaType", ctypes.c_uint32),
        ("TracksPerCylinder", ctypes.c_uint32),
        ("SectorsPerTrack", ctypes.c_uint32),
        ("BytesPerSector", ctypes.c_uint32),
    ]


class DISK_GEOMETRY_EX(ctypes.Structure):
    _fields_ = [
        ("Geometry", DISK_GEOMETRY),
        ("DiskSize", ctypes.c_int64),
        ("Data", ctypes.c_uint8 * 1),
    ]


class STORAGE_PROPERTY_QUERY(ctypes.Structure):
    _fields_ = [
        ("PropertyId", ctypes.c_uint32),
        ("QueryType", ctypes.c_uint32),
        ("AdditionalParameters", ctypes.c_uint8 * 1),
    ]


class STORAGE_ACCESS_ALIGNMENT_DESCRIPTOR(ctypes.Structure):
    _fields_ = [
        ("Version", ctypes.c_uint32),
        ("Size", ctypes.c_uint32),
        ("BytesPerCacheLine", ctypes.c_uint32),
        ("BytesOffsetForCacheAlignment", ctypes.c_uint32),
        ("BytesPerLogicalSector", ctypes.c_uint32),
        ("BytesPerPhysicalSector", ctypes.c_uint32),
        ("BytesOffsetForPartitionAlignment", ctypes.c_uint32),
    ]


class PhysicalDriveMedia(ReadOnlyMedia):
    """
    Direct unbuffered sector-aligned media reader for physical drives.
    Guarantees GENERIC_READ access only, detects 512e/4Kn geometry, and isolates bad sectors.
    """

    def __init__(
        self,
        device_path: str,
        fill_pattern: bytes = b"\x00",
        retry_count: int = 3,
        identity: Optional[Dict[str, Any]] = None
    ):
        super().__init__()
        self._device_path = device_path
        self._fill_pattern = fill_pattern[:1] if fill_pattern else b"\x00"
        self._retry_count = max(0, retry_count)
        self._handle = None
        self._size = 0
        self._sector_size = 512
        self._physical_sector_size = 4096

        self._open_device()
        self._query_geometry()

        self._identity = identity or {
            "path": self._device_path,
            "sector_size": self._sector_size,
            "physical_sector_size": self._physical_sector_size,
            "size": self._size,
            "is_physical": True,
            "type": "PHYSICAL_DRIVE"
        }

    def _open_device(self) -> None:
        """Open raw drive handle with strict GENERIC_READ and unbuffered flags."""
        if sys.platform != "win32":
            # POSIX fallback
            try:
                flags = os.O_RDONLY
                if hasattr(os, "O_DIRECT"):
                    flags |= os.O_DIRECT
                self._handle = os.open(self._device_path, flags)
            except PermissionError:
                raise AccessDenied(self._device_path)
            except FileNotFoundError:
                raise DeviceNotFound(self._device_path)
            return

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.CreateFileW(
            self._device_path,
            GENERIC_READ,
            FILE_SHARE_READ | FILE_SHARE_WRITE,
            None,
            OPEN_EXISTING,
            FILE_FLAG_NO_BUFFERING | FILE_FLAG_RANDOM_ACCESS,
            None,
        )

        if handle == INVALID_HANDLE_VALUE or handle == 0:
            err = kernel32.GetLastError()
            if err == 5:  # ERROR_ACCESS_DENIED
                raise AccessDenied(self._device_path)
            elif err in (2, 3):  # ERROR_FILE_NOT_FOUND, ERROR_PATH_NOT_FOUND
                raise DeviceNotFound(self._device_path)
            else:
                raise AccessDenied(f"{self._device_path} (OS error {err})")

        self._handle = handle

    def _query_geometry(self) -> None:
        """Detect total disk capacity, logical sector size, and physical sector size."""
        if sys.platform != "win32":
            # POSIX size lookup
            try:
                self._size = os.lseek(self._handle, 0, os.SEEK_END)
                os.lseek(self._handle, 0, os.SEEK_SET)
            except Exception:
                self._size = 0
            self._sector_size = 512
            self._physical_sector_size = 4096
            return

        kernel32 = ctypes.windll.kernel32
        bytes_returned = ctypes.c_uint32(0)

        # 1. Query exact volume/disk byte length via IOCTL_DISK_GET_LENGTH_INFO FIRST.
        # On logical volume handles (e.g. \\.\E:), IOCTL_DISK_GET_DRIVE_GEOMETRY_EX can return
        # the whole underlying disk size instead of the partition/volume byte length.
        length_info = ctypes.c_int64(0)
        ok_len = kernel32.DeviceIoControl(
            self._handle,
            0x0007405C,  # IOCTL_DISK_GET_LENGTH_INFO
            None,
            0,
            ctypes.byref(length_info),
            ctypes.sizeof(length_info),
            ctypes.byref(bytes_returned),
            None,
        )
        if ok_len and length_info.value > 0:
            self._size = int(length_info.value)

        # 2. Query logical sector size (and fallback capacity) via IOCTL_DISK_GET_DRIVE_GEOMETRY_EX
        geom_ex = DISK_GEOMETRY_EX()
        ok = kernel32.DeviceIoControl(
            self._handle,
            IOCTL_DISK_GET_DRIVE_GEOMETRY_EX,
            None,
            0,
            ctypes.byref(geom_ex),
            ctypes.sizeof(geom_ex),
            ctypes.byref(bytes_returned),
            None,
        )
        if ok:
            if self._size <= 0 and geom_ex.DiskSize > 0:
                self._size = int(geom_ex.DiskSize)
            if geom_ex.Geometry.BytesPerSector > 0:
                self._sector_size = int(geom_ex.Geometry.BytesPerSector)

        # 3. Query physical sector alignment via IOCTL_STORAGE_QUERY_PROPERTY
        query = STORAGE_PROPERTY_QUERY()
        query.PropertyId = 6  # StorageAccessAlignmentProperty
        query.QueryType = 0   # PropertyStandardQuery

        alignment_desc = STORAGE_ACCESS_ALIGNMENT_DESCRIPTOR()
        ok_align = kernel32.DeviceIoControl(
            self._handle,
            IOCTL_STORAGE_QUERY_PROPERTY,
            ctypes.byref(query),
            ctypes.sizeof(query),
            ctypes.byref(alignment_desc),
            ctypes.sizeof(alignment_desc),
            ctypes.byref(bytes_returned),
            None,
        )
        if ok_align and alignment_desc.BytesPerPhysicalSector > 0:
            self._physical_sector_size = int(alignment_desc.BytesPerPhysicalSector)
            if alignment_desc.BytesPerLogicalSector > 0:
                self._sector_size = int(alignment_desc.BytesPerLogicalSector)
        else:
            self._physical_sector_size = max(self._sector_size, 4096)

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
        return True

    def _allocate_aligned_buffer(self, size: int) -> Tuple[ctypes.Array, int]:
        """Allocate a memory buffer aligned to 4096-byte boundaries for unbuffered I/O."""
        # Oversized allocation to guarantee alignment offset
        alignment = 4096
        raw_buf = ctypes.create_string_buffer(size + alignment)
        addr = ctypes.addressof(raw_buf)
        offset = (alignment - (addr % alignment)) % alignment
        return raw_buf, offset

    def _read_aligned(self, aligned_offset: int, aligned_length: int) -> bytes:
        if self._handle is None:
            raise RuntimeError("Drive handle is closed.")

        with self._lock:
            return self._read_with_retry(aligned_offset, aligned_length)

    def _read_with_retry(self, offset: int, length: int) -> bytes:
        """Execute unbuffered sector read with retry and single-sector bisection fallback."""
        success, data = self._try_read_direct(offset, length)
        if success:
            return data

        # If length is larger than one sector, bisect to isolate failing sectors
        sec = self._sector_size
        if length > sec:
            mid = ((length // 2) // sec) * sec
            if mid == 0:
                mid = sec
            left = self._read_with_retry(offset, mid)
            right = self._read_with_retry(offset + mid, length - mid)
            return left + right

        # Single sector failure: record error and return placeholder
        self.record_error_range(offset, offset + length)
        return self._fill_pattern * length

    @property
    def path(self) -> str:
        """Physical device path."""
        return self._device_path

    def _try_read_direct(self, offset: int, length: int) -> Tuple[bool, bytes]:
        """Attempt reading directly using Windows ReadFile or POSIX read."""
        if sys.platform != "win32":
            try:
                os.lseek(self._handle, offset, os.SEEK_SET)
                data = os.read(self._handle, length)
                if len(data) < length:
                    data = data.ljust(length, self._fill_pattern)
                return True, data
            except OSError as e:
                # ETIMEDOUT (110)
                if e.errno == 110:
                    raise DeviceTimeoutError(self._device_path)
                # ENODEV (19), ENXIO (6), EIO (5) indicate hardware device disconnection
                if e.errno in (5, 6, 19):
                    raise DeviceDisconnected(self._device_path)
                return False, b""

        kernel32 = ctypes.windll.kernel32
        for _ in range(self._retry_count):
            # Set 64-bit file pointer
            li_dist = ctypes.c_int64(offset)
            ok_pos = kernel32.SetFilePointerEx(self._handle, li_dist, None, 0)
            if not ok_pos:
                err = kernel32.GetLastError()
                if err in WIN32_DISCONNECT_ERRORS:
                    raise DeviceDisconnected(self._device_path, err)
                if err in WIN32_TIMEOUT_ERRORS:
                    raise DeviceTimeoutError(self._device_path, err)
                continue

            raw_buf, buf_offset = self._allocate_aligned_buffer(length)
            buf_ptr = ctypes.byref(raw_buf, buf_offset)
            bytes_read = ctypes.c_uint32(0)

            ok = kernel32.ReadFile(
                self._handle,
                buf_ptr,
                length,
                ctypes.byref(bytes_read),
                None
            )

            if ok and bytes_read.value == length:
                return True, bytes(raw_buf[buf_offset : buf_offset + length])

            err = kernel32.GetLastError()
            if err in WIN32_DISCONNECT_ERRORS:
                raise DeviceDisconnected(self._device_path, err)
            if err in WIN32_TIMEOUT_ERRORS:
                raise DeviceTimeoutError(self._device_path, err)

            if err not in (ERROR_CRC, ERROR_SECTOR_NOT_FOUND, ERROR_READ_FAULT, ERROR_IO_DEVICE):
                # Temporary or transient error, retry
                pass

        return False, b""

    def close(self) -> None:
        super().close()
        with self._lock:
            if self._handle is not None:
                if sys.platform == "win32":
                    ctypes.windll.kernel32.CloseHandle(self._handle)
                else:
                    try:
                        os.close(self._handle)
                    except OSError:
                        pass
                self._handle = None
