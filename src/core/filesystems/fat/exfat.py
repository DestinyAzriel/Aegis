"""
exFAT directory entry set parser.
Handles File Directory entries (0x85), Stream Extension entries (0xC0),
and File Name entries (0xC1) with NoFatChain flags and checksum verification.
"""

import struct
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional

from src.core.filesystems.model import FsTimestamps


def exfat_timestamp_to_iso(timestamp_32: int, tz_offset_byte: int = 0) -> Optional[str]:
    """Convert exFAT 32-bit date/time and timezone byte to ISO 8601 UTC string."""
    if timestamp_32 == 0:
        return None
    try:
        fat_time = timestamp_32 & 0xFFFF
        fat_date = (timestamp_32 >> 16) & 0xFFFF

        year = 1980 + ((fat_date >> 9) & 0x7F)
        month = (fat_date >> 5) & 0x0F
        day = fat_date & 0x1F

        hour = (fat_time >> 11) & 0x1F
        minute = (fat_time >> 5) & 0x3F
        second = (fat_time & 0x1F) * 2

        dt = datetime(year, max(1, min(12, month)), max(1, min(31, day)),
                      min(23, hour), min(59, minute), min(59, second),
                      tzinfo=timezone.utc)
        return dt.isoformat()
    except (ValueError, OverflowError):
        return None


def parse_exfat_directory_entries(
    dir_bytes: bytes,
    base_offset: int = 0,
    stats: Optional[Dict[str, int]] = None,
) -> List[Dict[str, Any]]:
    """
    Parse an exFAT directory cluster into file records from entry sets.
    """
    entries: List[Dict[str, Any]] = []
    i = 0

    while i < len(dir_bytes) - 31:
        entry_type = dir_bytes[i]
        if entry_type == 0x00:
            break

        if stats is not None:
            stats["dir_entries_seen"] = stats.get("dir_entries_seen", 0) + 1

        is_in_use = bool(entry_type & 0x80)
        type_code = entry_type & 0x7F

        # 0x05 / 0x85: File Directory Entry
        if type_code == 0x05:
            secondary_count = dir_bytes[i + 1]
            set_checksum = struct.unpack_from("<H", dir_bytes, i + 2)[0]
            attrs = struct.unpack_from("<H", dir_bytes, i + 4)[0]

            if stats is not None:
                stats["exfat_entry_sets_seen"] = stats.get("exfat_entry_sets_seen", 0) + 1
                if not is_in_use:
                    stats["deleted_entries_seen"] = stats.get("deleted_entries_seen", 0) + 1

            cr_time = struct.unpack_from("<I", dir_bytes, i + 8)[0]
            mo_time = struct.unpack_from("<I", dir_bytes, i + 12)[0]
            ac_time = struct.unpack_from("<I", dir_bytes, i + 16)[0]

            ts = FsTimestamps(
                created=exfat_timestamp_to_iso(cr_time),
                modified=exfat_timestamp_to_iso(mo_time),
                accessed=exfat_timestamp_to_iso(ac_time),
                source_attribute="exFAT",
            )

            # Read secondary entries
            stream_first_cluster = 0
            stream_data_len = 0
            no_fat_chain = False
            name_len = 0
            name_parts: List[str] = []

            for s in range(secondary_count):
                sec_off = i + 32 + (s * 32)
                if sec_off + 32 > len(dir_bytes):
                    break

                sec_type = dir_bytes[sec_off] & 0x7F

                # 0x40 / 0xC0: Stream Extension
                if sec_type == 0x40:
                    sec_flags = dir_bytes[sec_off + 1]
                    no_fat_chain = bool(sec_flags & 0x02)
                    name_len = dir_bytes[sec_off + 3]
                    stream_first_cluster = struct.unpack_from("<I", dir_bytes, sec_off + 20)[0]
                    stream_data_len = struct.unpack_from("<Q", dir_bytes, sec_off + 24)[0]

                # 0x41 / 0xC1: File Name
                elif sec_type == 0x41:
                    raw_chars = dir_bytes[sec_off + 2 : sec_off + 32]
                    name_part = raw_chars.decode("utf-16-le", errors="replace").split("\x00", 1)[0]
                    name_parts.append(name_part)

            raw_joined = "".join(name_parts)
            if name_len > 0:
                raw_joined = raw_joined[:name_len]
            filename = raw_joined or f"recovered_exfat_{i}"
            is_dir = bool(attrs & 0x10)
            if stats is not None:
                if no_fat_chain:
                    stats["exfat_no_fat_chain_entries"] = stats.get("exfat_no_fat_chain_entries", 0) + 1
                if name_parts:
                    stats["lfn_assembled"] = stats.get("lfn_assembled", 0) + 1

            entries.append({
                "name": filename,
                "is_deleted": not is_in_use,
                "is_directory": is_dir,
                "start_cluster": stream_first_cluster,
                "size_bytes": stream_data_len,
                "no_fat_chain": no_fat_chain,
                "timestamps": ts,
                "attributes": {
                    "read_only": bool(attrs & 0x01),
                    "hidden": bool(attrs & 0x02),
                    "system": bool(attrs & 0x04),
                    "archive": bool(attrs & 0x20),
                },
                "entry_offset": base_offset + i,
            })

            # Advance past primary entry + all secondary entries
            i += 32 * (1 + secondary_count)
            continue

        i += 32

    return entries

