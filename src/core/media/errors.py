"""
Media layer exceptions with Simple Mode user-friendly descriptions.
"""

from typing import Optional


class MediaError(Exception):
    """Base exception for all media access errors."""

    def __init__(self, message: str, user_hint: Optional[str] = None):
        super().__init__(message)
        self.message = message
        self.user_hint = user_hint or "Check the drive connection and try again."

    def to_user_dict(self) -> dict:
        """Plain-language explanation for Simple Mode UI."""
        return {
            "error_type": self.__class__.__name__,
            "message": self.message,
            "hint": self.user_hint,
        }


class DeviceNotFound(MediaError):
    """Source disk device or image file does not exist or is disconnected."""

    def __init__(self, path: str):
        super().__init__(
            f"Device or image not found: {path}",
            user_hint="The selected drive or file could not be found. Make sure external drives remain plugged in."
        )


class DeviceDisconnected(MediaError):
    """Source disk device was disconnected or lost communication during an operation."""

    def __init__(self, path: str, win32_code: Optional[int] = None):
        code_str = f" (code {win32_code:#x})" if win32_code is not None else ""
        super().__init__(
            f"Device was disconnected: {path}{code_str}",
            user_hint="The source drive was unplugged or lost connection. Reconnect the drive and restart the scan."
        )
        self.win32_code = win32_code


class DeviceTimeoutError(MediaError):
    """The drive controller stopped responding or timed out (firmware freeze / bus stall)."""

    def __init__(self, path: str, win32_code: Optional[int] = None):
        code_str = f" (code {win32_code:#x})" if win32_code is not None else ""
        super().__init__(
            f"Drive controller timed out: {path}{code_str}",
            user_hint="The drive controller stopped responding. The storage medium or USB adapter may have crashed or overheated."
        )
        self.win32_code = win32_code




class AccessDenied(MediaError):
    """Insufficient privileges to open raw drive handle."""

    def __init__(self, path: str):
        super().__init__(
            f"Access denied opening media: {path}",
            user_hint="Administrator privileges are required to access physical drives. Please restart AegisRecover as Administrator."
        )


class GeometryUnavailable(MediaError):
    """Failed to query physical drive geometry or sector size."""

    def __init__(self, path: str, detail: str = ""):
        super().__init__(
            f"Drive geometry query failed for {path}: {detail}",
            user_hint="Drive geometry could not be detected. The drive controller may be malfunctioning or in sleep mode."
        )


class AlignmentError(MediaError):
    """Buffer or range alignment violation during Direct I/O."""

    def __init__(self, offset: int, length: int, sector_size: int):
        super().__init__(
            f"Alignment error: offset {offset} or length {length} not aligned to sector size {sector_size}",
            user_hint="Internal disk alignment issue. Sector requests must align with the drive hardware configuration."
        )


class ReadFault(MediaError):
    """Physical read error or bad sector detected on media."""

    def __init__(self, offset: int, length: int, code: int):
        super().__init__(
            f"Read fault at offset {offset} (length {length}), OS error code {code:#x}",
            user_hint="Bad sectors encountered on source drive. Data in these sectors may be permanently unreadable."
        )


class NotSupportedYet(MediaError):
    """Requested media format is recognized but not yet supported."""

    def __init__(self, format_name: str):
        super().__init__(
            f"Format '{format_name}' is not supported yet.",
            user_hint=f"Support for {format_name} forensic images is scheduled in a future release."
        )
