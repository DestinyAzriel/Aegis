"""
NTFS $UsnJrnl:$J and $LogFile parser for forensic timeline event extraction.
"""

import struct
from typing import Iterator, List
from src.core.filesystems.model import TimelineEvent
from src.core.filesystems.ntfs.attributes import filetime_to_iso

USN_REASONS = {
    0x00000001: "DATA_OVERWRITE",
    0x00000002: "DATA_EXTEND",
    0x00000004: "DATA_TRUNCATION",
    0x00000010: "NAMED_DATA_OVERWRITE",
    0x00000100: "FILE_CREATE",
    0x00000200: "FILE_DELETE",
    0x00001000: "RENAME_OLD_NAME",
    0x00002000: "RENAME_NEW_NAME",
    0x00010000: "SECURITY_CHANGE",
    0x80000000: "CLOSE",
}


def parse_usn_records(data: bytes) -> Iterator[TimelineEvent]:
    """
    Parse a stream of USN_RECORD_V2 entries from $UsnJrnl:$J.
    """
    offset = 0
    while offset < len(data) - 60:
        rec_len = struct.unpack_from("<I", data, offset)[0]
        if rec_len < 60 or offset + rec_len > len(data):
            # Advance to find next record or break
            offset += 8
            continue

        major_ver = struct.unpack_from("<H", data, offset + 4)[0]
        if major_ver != 2:
            offset += rec_len
            continue

        file_ref = struct.unpack_from("<Q", data, offset + 8)[0] & 0x0000FFFFFFFFFFFF
        timestamp_raw = struct.unpack_from("<Q", data, offset + 24)[0]
        timestamp = filetime_to_iso(timestamp_raw) or "1970-01-01T00:00:00Z"
        reason_mask = struct.unpack_from("<I", data, offset + 40)[0]

        fn_len = struct.unpack_from("<H", data, offset + 56)[0]
        fn_off = struct.unpack_from("<H", data, offset + 58)[0]

        filename = ""
        if fn_len > 0 and offset + fn_off + fn_len <= len(data):
            raw_fn = data[offset + fn_off : offset + fn_off + fn_len]
            try:
                filename = raw_fn.decode("utf-16-le", errors="replace")
            except Exception:
                filename = "unknown"

        # Determine human-readable reason
        reasons = [desc for bit, desc in USN_REASONS.items() if (reason_mask & bit)]
        reason_str = " | ".join(reasons) if reasons else f"0x{reason_mask:08X}"

        yield TimelineEvent(
            timestamp=timestamp,
            event_type="USN_JOURNAL",
            node_id=f"ntfs:rec{file_ref}",
            path=filename,
            reason=reason_str,
            details={"raw_reason": reason_mask, "file_ref": file_ref},
        )

        offset += rec_len

