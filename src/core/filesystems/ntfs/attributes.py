"""
NTFS attribute parsers: $STANDARD_INFORMATION, $FILE_NAME, $DATA (resident/ADS),
and Windows FILETIME to ISO 8601 timestamp conversion.
"""

import struct
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional, Tuple, List

from src.core.filesystems.model import FsTimestamps, DataRun
from src.core.filesystems.ntfs.runlist import decode_runlist


def filetime_to_iso(filetime: int) -> Optional[str]:
    """Convert Windows 64-bit FILETIME (100ns since 1601-01-01) to ISO 8601 UTC."""
    if filetime <= 0 or filetime > 0x7FFFFFFFFFFFFFFF:
        return None
    try:
        dt = datetime(1601, 1, 1, tzinfo=timezone.utc) + timedelta(microseconds=filetime // 10)
        return dt.isoformat()
    except (OverflowError, ValueError):
        return None


def parse_standard_information(data: bytes) -> Tuple[FsTimestamps, Dict[str, Any]]:
    """Parse $STANDARD_INFORMATION (0x10) attribute content."""
    if len(data) < 48:
        return FsTimestamps(source_attribute="$SI"), {}

    cr = struct.unpack_from("<Q", data, 0)[0]
    mo = struct.unpack_from("<Q", data, 8)[0]
    ch = struct.unpack_from("<Q", data, 16)[0]
    ac = struct.unpack_from("<Q", data, 24)[0]
    dos_flags = struct.unpack_from("<I", data, 32)[0]

    ts = FsTimestamps(
        created=filetime_to_iso(cr),
        modified=filetime_to_iso(mo),
        changed=filetime_to_iso(ch),
        accessed=filetime_to_iso(ac),
        source_attribute="$SI",
    )
    attrs = {
        "read_only": bool(dos_flags & 0x01),
        "hidden": bool(dos_flags & 0x02),
        "system": bool(dos_flags & 0x04),
        "archive": bool(dos_flags & 0x20),
    }
    return ts, attrs


def parse_file_name(data: bytes) -> Tuple[int, int, str, int, FsTimestamps]:
    """
    Parse $FILE_NAME (0x30) attribute content.
    Returns (parent_record_id, parent_sequence, filename, namespace, timestamps).
    """
    if len(data) < 66:
        return 0, 0, "", 0, FsTimestamps(source_attribute="$FN")

    parent_ref = struct.unpack_from("<Q", data, 0)[0]
    parent_record_id = parent_ref & 0x0000FFFFFFFFFFFF
    parent_sequence = parent_ref >> 48

    cr = struct.unpack_from("<Q", data, 8)[0]
    mo = struct.unpack_from("<Q", data, 16)[0]
    ch = struct.unpack_from("<Q", data, 24)[0]
    ac = struct.unpack_from("<Q", data, 32)[0]

    ts = FsTimestamps(
        created=filetime_to_iso(cr),
        modified=filetime_to_iso(mo),
        changed=filetime_to_iso(ch),
        accessed=filetime_to_iso(ac),
        source_attribute="$FN",
    )

    name_len = data[64]
    namespace = data[65]

    name_bytes = data[66 : 66 + (name_len * 2)]
    try:
        filename = name_bytes.decode("utf-16-le", errors="replace")
    except Exception:
        filename = f"recovered_fn_{parent_record_id}"

    return parent_record_id, parent_sequence, filename, namespace, ts


def parse_data_attribute(
    attr_header: bytes,
    full_record: bytes,
    offset: int,
    cluster_size: int,
    volume_size: Optional[int] = None,
) -> Tuple[Optional[bytes], List[DataRun], int, str, bool, bool]:
    """
    Parse $DATA (0x80) attribute.
    Returns (resident_data, data_runs, real_size, stream_name, is_compressed, is_encrypted).
    """
    non_resident = attr_header[8]
    name_len = attr_header[9]
    name_off = struct.unpack_from("<H", attr_header, 10)[0]
    flags = struct.unpack_from("<H", attr_header, 12)[0]

    is_compressed = bool(flags & 0x0001)
    is_encrypted = bool(flags & 0x4000)

    stream_name = ""
    if name_len > 0 and name_off > 0:
        raw_name = full_record[offset + name_off : offset + name_off + (name_len * 2)]
        try:
            stream_name = raw_name.decode("utf-16-le", errors="replace")
        except Exception:
            stream_name = "ADS"

    if non_resident == 0:
        # Resident data
        content_size = struct.unpack_from("<I", attr_header, 16)[0]
        content_off = struct.unpack_from("<H", attr_header, 20)[0]
        data_slice = full_record[offset + content_off : offset + content_off + content_size]
        return data_slice, [], len(data_slice), stream_name, is_compressed, is_encrypted

    # Non-resident data
    real_size = struct.unpack_from("<Q", attr_header, 48)[0]
    runlist_off = struct.unpack_from("<H", attr_header, 32)[0]
    runlist_bytes = full_record[offset + runlist_off :]
    runs = decode_runlist(runlist_bytes, cluster_size=cluster_size, volume_size=volume_size)

    return None, runs, real_size, stream_name, is_compressed, is_encrypted

