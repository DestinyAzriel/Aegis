"""
FAT directory entry parser supporting 8.3 names, LFN reassembly with checksums,
and 0xE5 deleted entry recovery with '?' first-character reconstruction.
"""

import struct
from datetime import datetime, timezone
from typing import List, Tuple, Optional, Dict, Any

from src.core.filesystems.model import (
    FsNode,
    NodeKind,
    NodeState,
    Recoverability,
    FsTimestamps,
    DataRun,
)


def lfn_checksum(short_name_11_bytes: bytes) -> int:
    """Calculate 8-bit checksum over an 11-byte FAT 8.3 short directory name."""
    chk = 0
    for b in short_name_11_bytes:
        chk = (((chk & 1) << 7) + (chk >> 1) + b) & 0xFF
    return chk


def fat_datetime_to_iso(fat_date: int, fat_time: int, tenths: int = 0) -> Optional[str]:
    """Convert FAT date and time words to ISO 8601 UTC string."""
    if fat_date == 0:
        return None
    try:
        year = 1980 + ((fat_date >> 9) & 0x7F)
        month = (fat_date >> 5) & 0x0F
        day = fat_date & 0x1F

        hour = (fat_time >> 11) & 0x1F
        minute = (fat_time >> 5) & 0x3F
        second = (fat_time & 0x1F) * 2 + (tenths // 100)

        dt = datetime(year, max(1, min(12, month)), max(1, min(31, day)),
                      min(23, hour), min(59, minute), min(59, second),
                      tzinfo=timezone.utc)
        return dt.isoformat()
    except (ValueError, OverflowError):
        return None


def parse_fat_directory_entries(
    dir_bytes: bytes,
    fat_type: str,
    base_offset: int = 0,
    stats: Optional[Dict[str, int]] = None,
) -> List[Dict[str, Any]]:
    """
    Parse a sequence of 32-byte FAT directory entries, reassembling LFN entries.
    """
    entries: List[Dict[str, Any]] = []
    lfn_parts: List[str] = []
    expected_chk: Optional[int] = None
    lfn_has_deleted = False
    offset = 0

    while offset < len(dir_bytes) - 31:
        entry = dir_bytes[offset : offset + 32]
        first_byte = entry[0]

        # 0x00 marks end of directory
        if first_byte == 0x00:
            break

        if stats is not None:
            stats["dir_entries_seen"] = stats.get("dir_entries_seen", 0) + 1

        attr = entry[11]

        # 0x0F marks an LFN (Long File Name) entry
        if attr == 0x0F:
            if stats is not None:
                stats["lfn_entries_seen"] = stats.get("lfn_entries_seen", 0) + 1
            seq = entry[0]
            # LFN entries are deleted if their seq is 0xE5
            is_lfn_deleted = (seq == 0xE5)
            # Start of a new active LFN sequence clears any orphaned deleted/stale LFN parts
            if not is_lfn_deleted and (seq & 0x40) != 0:
                lfn_parts.clear()
                lfn_has_deleted = False
            if is_lfn_deleted:
                lfn_has_deleted = True
            chk = entry[13]

            chars = (
                entry[1:11].decode("utf-16-le", errors="replace") +
                entry[14:26].decode("utf-16-le", errors="replace") +
                entry[28:32].decode("utf-16-le", errors="replace")
            )
            # Strip trailing null / 0xFFFF padding
            clean_chars = chars.split("\x00")[0].replace("\uffff", "")
            lfn_parts.insert(0, clean_chars)
            expected_chk = chk
            offset += 32
            continue

        # Normal or Deleted 8.3 entry
        is_deleted = (first_byte == 0xE5)
        if stats is not None and is_deleted:
            stats["deleted_entries_seen"] = stats.get("deleted_entries_seen", 0) + 1
        raw_name = bytearray(entry[0:11])

        first_char_reconstructed = False
        if is_deleted:
            raw_name[0] = ord("?")
            first_char_reconstructed = True

        short_main = raw_name[0:8].decode("latin1", errors="replace").rstrip()
        short_ext = raw_name[8:11].decode("latin1", errors="replace").rstrip()
        short_name = f"{short_main}.{short_ext}" if short_ext else short_main

        # Check LFN match
        filename = short_name
        has_lfn = False
        if lfn_parts:
            # Checksum test on raw short name
            calc_chk = lfn_checksum(bytes(entry[0:11]))
            if not is_deleted:
                if not lfn_has_deleted and expected_chk == calc_chk:
                    filename = "".join(lfn_parts)
                    has_lfn = True
                elif expected_chk != calc_chk and stats is not None:
                    stats["lfn_checksum_mismatches"] = stats.get("lfn_checksum_mismatches", 0) + 1
            else:
                # Deleted file: accept LFN if marked deleted OR if checksum matches any plausible original first byte
                suffix = bytes(entry[1:11])
                chk_matches_any = any(
                    lfn_checksum(bytes([c]) + suffix) == expected_chk
                    for c in range(0x20, 0xFF)
                )
                if lfn_has_deleted or chk_matches_any:
                    filename = "".join(lfn_parts)
                    has_lfn = True
            if stats is not None and has_lfn:
                stats["lfn_assembled"] = stats.get("lfn_assembled", 0) + 1

        lfn_parts.clear()
        expected_chk = None
        lfn_has_deleted = False

        # Parse cluster & size
        if fat_type == "FAT32":
            clus_hi = struct.unpack_from("<H", entry, 20)[0]
            clus_lo = struct.unpack_from("<H", entry, 26)[0]
            start_cluster = (clus_hi << 16) | clus_lo
        else:
            start_cluster = struct.unpack_from("<H", entry, 26)[0]

        file_size = struct.unpack_from("<I", entry, 28)[0]

        # Timestamps
        cr_time = struct.unpack_from("<H", entry, 14)[0]
        cr_date = struct.unpack_from("<H", entry, 16)[0]
        mo_time = struct.unpack_from("<H", entry, 22)[0]
        mo_date = struct.unpack_from("<H", entry, 24)[0]
        ac_date = struct.unpack_from("<H", entry, 18)[0]

        ts = FsTimestamps(
            created=fat_datetime_to_iso(cr_date, cr_time),
            modified=fat_datetime_to_iso(mo_date, mo_time),
            accessed=fat_datetime_to_iso(ac_date, 0),
            source_attribute="FAT_2S_RESOLUTION",
        )

        is_dir = bool(attr & 0x10)
        is_vol = bool(attr & 0x08)

        # Skip volume label entries and dot entries
        if is_vol or filename in (".", ".."):
            offset += 32
            continue

        entries.append({
            "name": filename,
            "short_name": short_name,
            "has_lfn": has_lfn,
            "is_deleted": is_deleted,
            "is_directory": is_dir,
            "start_cluster": start_cluster,
            "size_bytes": file_size,
            "timestamps": ts,
            "attributes": {
                "read_only": bool(attr & 0x01),
                "hidden": bool(attr & 0x02),
                "system": bool(attr & 0x04),
                "archive": bool(attr & 0x20),
            },
            "first_char_reconstructed": first_char_reconstructed and not has_lfn,
            "entry_offset": base_offset + offset,
        })

        offset += 32

    return entries

