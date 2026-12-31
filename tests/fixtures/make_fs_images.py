"""
Synthetic filesystem image generators for unit tests.

All images are created from pure Python (no external tools) and are
written to a temporary directory. Each generator returns a path to
the created image and a ground-truth manifest dict.

Usage:
    path, truth = make_fat32_volume("/tmp/fat32_test.img")
    path, truth = make_ntfs_volume("/tmp/ntfs_test.img")
"""

from __future__ import annotations

import os
import struct
import tempfile
from pathlib import Path
from typing import Any, Dict, Optional, Tuple


def _get_temp_dir() -> str:
    """Return local workspace temp directory on drive D to ensure sufficient disk space."""
    d = Path(__file__).resolve().parent.parent.parent / ".tmp"
    d.mkdir(exist_ok=True)
    return str(d)


# ---------------------------------------------------------------------------
# FAT32 image generator
# ---------------------------------------------------------------------------

def _pack_fat32_bpb(
    total_sectors: int = 2048,
    sectors_per_cluster: int = 1,
    sectors_per_fat: int = 32,
    root_cluster: int = 2,
) -> bytes:
    """Return a minimal 512-byte FAT32 boot sector."""
    bytes_per_sector = 512
    reserved = 32
    num_fats = 2
    root_entries = 0  # FAT32 uses cluster chain

    buf = bytearray(512)
    # Jump boot + OEM
    buf[0:3] = b"\xEB\x58\x90"
    buf[3:11] = b"MSWIN4.1"
    # BPB
    struct.pack_into("<H", buf, 11, bytes_per_sector)
    buf[13] = sectors_per_cluster
    struct.pack_into("<H", buf, 14, reserved)
    buf[16] = num_fats
    struct.pack_into("<H", buf, 17, root_entries)
    struct.pack_into("<H", buf, 19, 0)  # total sectors 16 (use 32-bit)
    buf[21] = 0xF8  # media descriptor: fixed disk
    struct.pack_into("<H", buf, 22, 0)  # FAT size 16 = 0 for FAT32
    struct.pack_into("<H", buf, 24, 63)  # sectors per track
    struct.pack_into("<H", buf, 26, 255)  # number of heads
    struct.pack_into("<I", buf, 28, 0)   # hidden sectors
    struct.pack_into("<I", buf, 32, total_sectors)
    # FAT32 extended BPB
    struct.pack_into("<I", buf, 36, sectors_per_fat)
    struct.pack_into("<H", buf, 40, 0)  # ext flags
    struct.pack_into("<H", buf, 42, 0)  # FS version
    struct.pack_into("<I", buf, 44, root_cluster)
    struct.pack_into("<H", buf, 48, 1)   # FS info sector
    struct.pack_into("<H", buf, 50, 6)   # backup boot sector
    buf[64] = 0x80   # drive number
    buf[66] = 0x29   # extended boot signature
    struct.pack_into("<I", buf, 67, 0xDEADBEEF)  # volume ID
    buf[71:82] = b"AEGISTEST  "  # volume label
    buf[82:90] = b"FAT32   "    # filesystem type
    # Boot signature
    buf[510] = 0x55
    buf[511] = 0xAA
    return bytes(buf)


def _make_fat32_entry(
    name_8_3: bytes,       # exactly 11 bytes
    attr: int,
    start_cluster: int,
    file_size: int,
    created_date: int = 0x5365,  # 2022-11-05
    created_time: int = 0x8000,
) -> bytes:
    """Return a 32-byte FAT directory entry."""
    entry = bytearray(32)
    entry[0:11] = name_8_3
    entry[11] = attr
    struct.pack_into("<H", entry, 14, created_time)
    struct.pack_into("<H", entry, 16, created_date)
    struct.pack_into("<H", entry, 18, created_date)  # accessed
    struct.pack_into("<H", entry, 20, start_cluster >> 16)   # cluster high
    struct.pack_into("<H", entry, 22, created_time)
    struct.pack_into("<H", entry, 24, created_date)
    struct.pack_into("<H", entry, 26, start_cluster & 0xFFFF)  # cluster low
    struct.pack_into("<I", entry, 28, file_size)
    return bytes(entry)


def _make_lfn_entry(name_part: str, seq: int, checksum: int, last: bool = False) -> bytes:
    """Return a 32-byte LFN directory entry for up to 13 UCS-2 chars."""
    entry = bytearray(32)
    seq_byte = seq | (0x40 if last else 0)
    entry[0] = seq_byte
    entry[11] = 0x0F   # LFN attribute
    entry[13] = checksum

    # pad name_part to 13 chars with \x00 then \xFF
    padded = name_part.ljust(13, "\x00")
    encoded = padded.encode("utf-16-le")[:26]
    # positions 1-10, 14-25, 28-31
    entry[1:11] = encoded[0:10]
    entry[14:26] = encoded[10:22]
    entry[28:32] = encoded[22:26]
    return bytes(entry)


def _lfn_checksum(short_name_11: bytes) -> int:
    chk = 0
    for b in short_name_11:
        chk = (((chk & 1) << 7) + (chk >> 1) + b) & 0xFF
    return chk


def make_fat32_volume(path: Optional[str] = None) -> Tuple[str, Dict[str, Any]]:
    """
    Create a minimal FAT32 volume image with:
      - An 8.3 file: HELLO   TXT (cluster 3, 11 bytes allocated)
      - An LFN file: LongFileNameDoc.txt (cluster 4)
      - A deleted file: DELETED TXT (first byte replaced with 0xE5, cluster 5)
      - A subdirectory: SUBDIR~1 (cluster 6)
      - A file inside the subdirectory: INNER   TXT (cluster 7)

    Returns (image_path, ground_truth_dict).
    """
    if path is None:
        fd, path = tempfile.mkstemp(suffix=".img")
        os.close(fd)

    sectors_per_cluster = 1
    bytes_per_sector = 512
    cluster_size = bytes_per_sector * sectors_per_cluster
    reserved = 32
    num_fats = 2
    sectors_per_fat = 32
    total_sectors = 70000  # >= 65525 clusters required by MS FAT spec for FAT32 classification

    data_start_sector = reserved + num_fats * sectors_per_fat  # 96
    data_start_offset = data_start_sector * bytes_per_sector    # 49152

    img = bytearray(total_sectors * bytes_per_sector)

    # Boot sector
    boot = bytearray(_pack_fat32_bpb(total_sectors, sectors_per_cluster, sectors_per_fat, root_cluster=2))
    img[0:512] = boot

    # FAT tables: cluster 2 = root dir (EOF), 3..7 = one-cluster files/dirs (EOF)
    fat_start = reserved * bytes_per_sector
    for fat_idx in range(num_fats):
        fat_off = fat_start + fat_idx * sectors_per_fat * bytes_per_sector
        # Cluster 0 media descriptor, cluster 1 reserved
        struct.pack_into("<I", img, fat_off + 0, 0x0FFFFFF8)
        struct.pack_into("<I", img, fat_off + 4, 0x0FFFFFFF)
        # EOF entries for clusters 2-7
        for c in range(2, 8):
            struct.pack_into("<I", img, fat_off + c * 4, 0x0FFFFFFF)

    # Root directory (cluster 2)
    root_offset = data_start_offset  # cluster 2 = first data cluster

    pos = root_offset  # write position inside img

    # 1. Plain 8.3 file: HELLO   TXT
    short_hello = b"HELLO   TXT"
    img[pos:pos + 32] = _make_fat32_entry(short_hello, 0x20, 3, 11)
    pos += 32

    # 2. LFN + 8.3 for LongFileNameDoc.txt  → 8.3 = LONGFI~1TXT
    long_name = "LongFileNameDoc.txt"
    short_long = b"LONGFI~1TXT"
    chk = _lfn_checksum(short_long)
    # Two LFN entries: seq=1 (chars 0-12), seq=2|LAST (chars 13-18 padded)
    part2 = long_name[13:].ljust(13, "\x00")
    part1 = long_name[:13]
    lfn2 = _make_lfn_entry(part2, 2, chk, last=True)
    lfn1 = _make_lfn_entry(part1, 1, chk, last=False)
    img[pos:pos + 32] = lfn2
    pos += 32
    img[pos:pos + 32] = lfn1
    pos += 32
    img[pos:pos + 32] = _make_fat32_entry(short_long, 0x20, 4, 1024)
    pos += 32

    # 3. Deleted file: DELETED TXT  (first byte → 0xE5)
    short_del = bytearray(b"DELETEDTXT ")
    short_del[0] = 0xE5
    img[pos:pos + 32] = _make_fat32_entry(bytes(short_del), 0x20, 5, 42)
    pos += 32

    # 4. Subdirectory: SUBDIR  DIR (attr 0x10)
    short_sub = b"SUBDIR     "
    img[pos:pos + 32] = _make_fat32_entry(short_sub, 0x10, 6, 0)
    pos += 32

    # Subdirectory cluster (cluster 6 = data_start + 4 clusters)
    sub_offset = data_start_offset + 4 * cluster_size
    sub_pos = sub_offset
    # Dot and dotdot entries
    img[sub_pos:sub_pos + 32] = _make_fat32_entry(b".          ", 0x10, 6, 0)
    sub_pos += 32
    img[sub_pos:sub_pos + 32] = _make_fat32_entry(b"..         ", 0x10, 2, 0)
    sub_pos += 32
    # INNER   TXT
    img[sub_pos:sub_pos + 32] = _make_fat32_entry(b"INNER   TXT", 0x20, 7, 100)

    # File content (cluster 3 = data_start + 1 cluster)
    content_offset = data_start_offset + 1 * cluster_size
    img[content_offset:content_offset + 11] = b"Hello World"

    Path(path).write_bytes(bytes(img))

    truth: Dict[str, Any] = {
        "fs_type": "FAT32",
        "files": [
            {"name": "HELLO.TXT", "state": "ALLOCATED", "size": 11, "cluster": 3},
            {"name": "LongFileNameDoc.txt", "state": "ALLOCATED", "size": 1024, "cluster": 4, "has_lfn": True},
            {"name": "?ELETEDT.XT", "state": "DELETED", "size": 42, "cluster": 5},
            {"name": "SUBDIR", "state": "ALLOCATED", "is_dir": True, "cluster": 6},
        ],
        "subdir_files": [
            {"name": "INNER   TXT", "state": "ALLOCATED", "size": 100, "cluster": 7},
        ],
    }
    return path, truth


# ---------------------------------------------------------------------------
# NTFS image generator
# ---------------------------------------------------------------------------

def _ntfs_filetime(year: int = 2022, month: int = 11, day: int = 5) -> int:
    """Return a Windows FILETIME (100-ns ticks since 1601-01-01) as int."""
    import datetime
    dt = datetime.datetime(year, month, day, tzinfo=datetime.timezone.utc)
    epoch = datetime.datetime(1601, 1, 1, tzinfo=datetime.timezone.utc)
    delta = dt - epoch
    return int(delta.total_seconds() * 10_000_000)


def _pack_ntfs_mft_record(
    record_id: int,
    name: str,
    parent_rec: int = 5,
    is_directory: bool = False,
    is_deleted: bool = False,
    file_size: int = 0,
    resident_data: Optional[bytes] = None,
    record_size: int = 1024,
) -> bytes:
    """
    Build a minimal syntactically correct NTFS MFT record.
    Includes $STANDARD_INFORMATION (0x10), $FILE_NAME (0x30),
    and $DATA (0x80) for files. Applies a correct Update Sequence.
    """
    buf = bytearray(record_size)

    flags = 0
    if not is_deleted:
        flags |= 0x01  # in-use
    if is_directory:
        flags |= 0x02

    # MFT record header (48 bytes)
    buf[0:4] = b"FILE"
    usa_offset = 48
    usa_count = (record_size // 512) + 1   # 1 USN + 2 replacements for 1024-byte record
    struct.pack_into("<H", buf, 4, usa_offset)      # USA offset
    struct.pack_into("<H", buf, 6, usa_count)        # USA count
    struct.pack_into("<Q", buf, 8, 1)               # $LogFile LSN
    struct.pack_into("<H", buf, 16, 1)              # sequence number
    struct.pack_into("<H", buf, 18, 0)              # link count
    first_attr_off = usa_offset + usa_count * 2     # skip USA array
    # Align to 8
    first_attr_off = (first_attr_off + 7) & ~7
    struct.pack_into("<H", buf, 20, first_attr_off)  # first attribute offset
    struct.pack_into("<H", buf, 22, flags)
    struct.pack_into("<I", buf, 24, 0)              # used size (filled later)
    struct.pack_into("<I", buf, 28, record_size)    # allocated size
    struct.pack_into("<Q", buf, 32, 0)              # base record (0 = primary)
    struct.pack_into("<H", buf, 40, 1)              # next attr ID

    pos = first_attr_off

    # $STANDARD_INFORMATION (0x10) — 48-byte content
    si_content = bytearray(48)
    ft = _ntfs_filetime()
    for i in range(4):
        struct.pack_into("<Q", si_content, i * 8, ft)
    si_total = 24 + 48  # header + content
    struct.pack_into("<I", buf, pos, 0x10)          # attr type
    struct.pack_into("<I", buf, pos + 4, si_total)  # attr length
    buf[pos + 8] = 0x00  # resident form
    buf[pos + 9] = 0     # name length
    struct.pack_into("<H", buf, pos + 10, 0)        # name offset
    struct.pack_into("<H", buf, pos + 12, 0)        # flags
    struct.pack_into("<H", buf, pos + 14, 0)        # attr ID
    struct.pack_into("<I", buf, pos + 16, 48)       # content length
    struct.pack_into("<H", buf, pos + 20, 24)       # content offset (from attr start)
    buf[pos + 24 : pos + 72] = si_content
    pos += si_total

    # $FILE_NAME (0x30) — variable length content
    name_utf16 = name.encode("utf-16-le")
    fn_content = bytearray(66 + len(name_utf16))
    struct.pack_into("<Q", fn_content, 0, (parent_rec & 0xFFFFFFFFFFFF) | (1 << 48))  # parent ref
    for i in range(4):
        struct.pack_into("<Q", fn_content, 8 + i * 8, ft)
    struct.pack_into("<Q", fn_content, 40, file_size)  # allocated size
    struct.pack_into("<Q", fn_content, 48, file_size)  # real size
    fn_content[64] = len(name)      # name length in chars
    fn_content[65] = 1              # namespace: Win32
    fn_content[66:] = name_utf16

    fn_content_len = len(fn_content)
    fn_total = ((24 + fn_content_len) + 7) & ~7
    struct.pack_into("<I", buf, pos, 0x30)
    struct.pack_into("<I", buf, pos + 4, fn_total)
    buf[pos + 8] = 0x00
    buf[pos + 9] = 0
    struct.pack_into("<H", buf, pos + 10, 0)
    struct.pack_into("<H", buf, pos + 12, 0)
    struct.pack_into("<H", buf, pos + 14, 1)
    struct.pack_into("<I", buf, pos + 16, fn_content_len)
    struct.pack_into("<H", buf, pos + 20, 24)
    buf[pos + 24 : pos + 24 + fn_content_len] = fn_content
    pos += fn_total

    # $DATA (0x80)
    data_content = resident_data or b""
    if data_content or not is_directory:
        dc_len = len(data_content)
        da_total = ((24 + dc_len) + 7) & ~7
        if pos + da_total < record_size - 8:
            struct.pack_into("<I", buf, pos, 0x80)
            struct.pack_into("<I", buf, pos + 4, da_total)
            buf[pos + 8] = 0x00
            buf[pos + 9] = 0
            struct.pack_into("<H", buf, pos + 10, 0)
            struct.pack_into("<H", buf, pos + 12, 0)
            struct.pack_into("<H", buf, pos + 14, 2)
            struct.pack_into("<I", buf, pos + 16, dc_len)
            struct.pack_into("<H", buf, pos + 20, 24)
            buf[pos + 24 : pos + 24 + dc_len] = data_content
            pos += da_total

    # End marker
    if pos + 4 <= record_size:
        struct.pack_into("<I", buf, pos, 0xFFFFFFFF)

    # Update used size
    struct.pack_into("<I", buf, 24, pos)

    # Apply Update Sequence: set USN value = 0x0001
    usn_val = bytearray(2)
    usn_val[0] = 0x01
    usn_val[1] = 0x00
    buf[usa_offset] = usn_val[0]
    buf[usa_offset + 1] = usn_val[1]

    # Save and replace last 2 bytes of each 512-byte sector
    num_sectors = record_size // 512
    for s in range(num_sectors):
        sector_end = (s + 1) * 512
        orig = buf[sector_end - 2 : sector_end]
        # Save originals into USA
        repl_off = usa_offset + 2 + s * 2
        buf[repl_off : repl_off + 2] = orig
        # Replace with USN
        buf[sector_end - 2 : sector_end] = usn_val

    return bytes(buf)


def make_ntfs_volume(path: Optional[str] = None, cluster_size: int = 4096) -> Tuple[str, Dict[str, Any]]:
    """
    Create a minimal NTFS volume image with:
      - System records 0-11 ($MFT, $MFTMirr, $LogFile, $Volume, $AttrDef, ., $Bitmap, $Boot,
        $BadClus, $Secure, $UpCase, $Extend)
      - Record 5: root directory (.)
      - Record 12: regular allocated file "hello.txt" with resident content
      - Record 13: deleted file "deleted.txt"
      - Record 14: subdirectory "subdir"
      - Record 15: file inside subdir "inner.txt"

    Returns (image_path, ground_truth_dict).
    """
    if path is None:
        fd, path = tempfile.mkstemp(suffix=".img")
        os.close(fd)

    volume_size = 8 * 1024 * 1024    # 8 MB
    sectors_per_cluster = cluster_size // 512
    record_size = 1024
    mft_cluster_start = 4

    buf = bytearray(volume_size)

    # --- Boot sector ---
    boot = bytearray(512)
    boot[0:3] = b"\xEB\x52\x90"
    boot[3:11] = b"NTFS    "
    struct.pack_into("<H", boot, 11, 512)              # bytes/sector
    boot[13] = sectors_per_cluster                     # sectors/cluster
    struct.pack_into("<H", boot, 14, 0)                # reserved sectors
    boot[21] = 0xF8                                    # media
    struct.pack_into("<H", boot, 24, 63)               # sectors/track
    struct.pack_into("<H", boot, 26, 255)              # heads
    struct.pack_into("<Q", boot, 40, volume_size // 512)  # total sectors
    struct.pack_into("<Q", boot, 48, mft_cluster_start)   # MFT LCN
    struct.pack_into("<Q", boot, 56, 2)                # MFTMirr LCN
    boot[64] = 0xF6  # clusters per record: negative exponent: -10 → 2^10 = 1024 bytes
    boot[68] = 1     # clusters per index buffer
    struct.pack_into("<Q", boot, 72, 0xABCD1234)       # volume serial
    boot[510] = 0x55
    boot[511] = 0xAA
    buf[0:512] = boot

    mft_offset = mft_cluster_start * cluster_size

    # Build MFT records
    # Records 0-4, 6-11: minimal stubs (name only, treated as system)
    system_names = [
        "$MFT", "$MFTMirr", "$LogFile", "$Volume", "$AttrDef",
        ".",        # 5 = root
        "$Bitmap", "$Boot", "$BadClus", "$Secure", "$UpCase", "$Extend",
    ]

    for rec_id, rec_name in enumerate(system_names):
        is_dir = rec_id in (5,)  # only root is a directory here
        rec_bytes = _pack_ntfs_mft_record(
            record_id=rec_id,
            name=rec_name,
            parent_rec=5 if rec_id != 5 else 5,
            is_directory=is_dir,
            record_size=record_size,
        )
        rec_start = mft_offset + rec_id * record_size
        buf[rec_start : rec_start + record_size] = rec_bytes

    # Record 12: allocated file hello.txt
    r12 = _pack_ntfs_mft_record(
        record_id=12,
        name="hello.txt",
        parent_rec=5,
        is_directory=False,
        is_deleted=False,
        file_size=11,
        resident_data=b"Hello World",
        record_size=record_size,
    )
    buf[mft_offset + 12 * record_size : mft_offset + 13 * record_size] = r12

    # Record 13: deleted file deleted.txt
    r13 = _pack_ntfs_mft_record(
        record_id=13,
        name="deleted.txt",
        parent_rec=5,
        is_directory=False,
        is_deleted=True,
        file_size=256,
        record_size=record_size,
    )
    buf[mft_offset + 13 * record_size : mft_offset + 14 * record_size] = r13

    # Record 14: subdirectory
    r14 = _pack_ntfs_mft_record(
        record_id=14,
        name="subdir",
        parent_rec=5,
        is_directory=True,
        record_size=record_size,
    )
    buf[mft_offset + 14 * record_size : mft_offset + 15 * record_size] = r14

    # Record 15: file inside subdir
    r15 = _pack_ntfs_mft_record(
        record_id=15,
        name="inner.txt",
        parent_rec=14,
        is_directory=False,
        is_deleted=False,
        file_size=100,
        resident_data=b"X" * 100,
        record_size=record_size,
    )
    buf[mft_offset + 15 * record_size : mft_offset + 16 * record_size] = r15

    Path(path).write_bytes(bytes(buf))

    truth: Dict[str, Any] = {
        "fs_type": "NTFS",
        "cluster_size": cluster_size,
        "mft_offset": mft_offset,
        "record_size": record_size,
        "files": [
            {"name": "hello.txt", "state": "ALLOCATED", "size": 11, "record_id": 12},
            {"name": "deleted.txt", "state": "DELETED", "size": 256, "record_id": 13},
            {"name": "subdir", "state": "ALLOCATED", "is_dir": True, "record_id": 14},
            {"name": "inner.txt", "state": "ALLOCATED", "size": 100, "record_id": 15, "parent": "subdir"},
        ],
    }
    return path, truth


if __name__ == "__main__":
    fat_path, fat_truth = make_fat32_volume()
    print(f"FAT32 image: {fat_path}")
    ntfs_path, ntfs_truth = make_ntfs_volume()
    print(f"NTFS image:  {ntfs_path}")

