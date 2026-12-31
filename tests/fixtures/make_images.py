"""
Synthetic disk image generator for AegisRecover tests.

Generates deterministic disk images with known structure for partition and media layer testing.
No real hardware or evidence data — all synthetic and public-domain-safe.
"""

import os
import struct
import zlib
from pathlib import Path
from typing import Optional

# Default output directory
FIXTURE_DIR = Path(__file__).resolve().parent / "disk_images"


def _mbr_entry(
    boot: int,
    fs_type: int,
    start_lba: int,
    size_lba: int,
) -> bytes:
    """Pack a 16-byte MBR partition entry (CHS fields set to 0xFE for LBA-addressed)."""
    return struct.pack(
        "<BBBBBBBBII",
        boot,         # status
        0xFE, 0xFF, 0xFF,  # CHS start (irrelevant, LBA mode)
        fs_type,
        0xFE, 0xFF, 0xFF,  # CHS end (irrelevant)
        start_lba,
        size_lba,
    )


def _gpt_header(
    my_lba: int,
    alt_lba: int,
    first_usable: int,
    last_usable: int,
    disk_guid: bytes,
    partition_entry_lba: int,
    num_entries: int,
    entry_size: int,
    entry_array_crc32: int,
    header_crc32: int = 0,
) -> bytes:
    """
    Pack a 92-byte GPT header.
    If header_crc32 is 0 the field is computed automatically.
    """
    raw = struct.pack(
        "<8sIIIIQQQQ16sQIII",
        b"EFI PART",        # signature
        0x00010000,         # revision 1.0
        92,                 # header size
        0,                  # header CRC32 (placeholder)
        0,                  # reserved
        my_lba,
        alt_lba,
        first_usable,
        last_usable,
        disk_guid,
        partition_entry_lba,
        num_entries,
        entry_size,
        entry_array_crc32,
    )
    if header_crc32 == 0:
        crc = zlib.crc32(raw) & 0xFFFFFFFF
        # Patch CRC field at offset 16
        raw = raw[:16] + struct.pack("<I", crc) + raw[20:]
    return raw


def _gpt_entry(
    type_guid: bytes,
    unique_guid: bytes,
    start_lba: int,
    end_lba: int,
    attributes: int,
    name: str,
) -> bytes:
    """Pack a 128-byte GPT partition entry."""
    name_encoded = name.encode("utf-16le")[:72].ljust(72, b"\x00")
    return struct.pack(
        "<16s16sQQQ",
        type_guid,
        unique_guid,
        start_lba,
        end_lba,
        attributes,
    ) + name_encoded


# Well-known GUIDs (bytes, mixed-endian per UEFI spec)
_BASIC_DATA_GUID = bytes.fromhex("A2A0D0EBE5B9334387C068B6B72699C7")
_EFI_SYSTEM_GUID = bytes.fromhex("28732AC11FF8D211BA4B00A0C93EC93B")
_MICROSOFT_RESERVED = bytes.fromhex("16E3C9E30B5CDB4B817DF92DF00215AE")


def make_mbr_image(path: Optional[Path] = None, size_sectors: int = 2048) -> Path:
    """
    Create a 1 MiB MBR disk image with 2 primary partitions.

    Layout:
      Sector 0:    MBR (boot signature 0x55AA, 2 partition entries)
      Sectors 1-63: gap
      Sectors 64-127: partition 1 (FAT32, 64 sectors)
      Sectors 128-511: partition 2 (Linux, 384 sectors)

    Returns path to the created image file.
    """
    if path is None:
        FIXTURE_DIR.mkdir(parents=True, exist_ok=True)
        path = FIXTURE_DIR / "mbr_test.img"

    disk = bytearray(size_sectors * 512)

    # MBR partition table at offset 446
    p1 = _mbr_entry(0x80, 0x0C, 64, 64)    # FAT32 LBA, bootable
    p2 = _mbr_entry(0x00, 0x83, 128, 384)   # Linux
    disk[446:446+16] = p1
    disk[462:462+16] = p2
    disk[510] = 0x55
    disk[511] = 0xAA

    # Fill partition areas with recognisable byte pattern
    disk[64*512:(64+64)*512] = bytes([0xAA] * (64 * 512))
    disk[128*512:(128+384)*512] = bytes([0xBB] * (384 * 512))

    path.write_bytes(bytes(disk))
    return path


def make_gpt_image(path: Optional[Path] = None, size_sectors: int = 2048) -> Path:
    """
    Create a 1 MiB GPT disk image with 2 partitions.

    Layout:
      Sector 0:    Protective MBR
      Sector 1:    Primary GPT header
      Sectors 2-33: GPT partition entry array (128 entries × 128 bytes)
      Sector 34:   First usable sector (EFI System, 64 sectors)
      Sector 98:   Second partition (Basic Data, 300 sectors)
      Last sector: Backup GPT header
      Sectors [-33..-1]: Backup partition entry array

    Returns path to the created image file.
    """
    if path is None:
        FIXTURE_DIR.mkdir(parents=True, exist_ok=True)
        path = FIXTURE_DIR / "gpt_test.img"

    disk = bytearray(size_sectors * 512)
    last_lba = size_sectors - 1

    # Protective MBR
    disk[446:446+16] = _mbr_entry(0x00, 0xEE, 1, min(0xFFFFFFFF, last_lba))
    disk[510] = 0x55
    disk[511] = 0xAA

    # Build 128 partition entries (128 bytes each)
    entry_size = 128
    num_entries = 128
    guid_efi    = bytes(range(16))          # deterministic test GUIDs
    guid_data   = bytes(range(16, 32))
    guid_p1     = bytes(range(32, 48))
    guid_p2     = bytes(range(48, 64))
    disk_guid   = bytes(range(64, 80))

    p1 = _gpt_entry(_EFI_SYSTEM_GUID,  guid_p1, 34,  97,  0, "EFI System")
    p2 = _gpt_entry(_BASIC_DATA_GUID,  guid_p2, 98, 397,  0, "Basic Data")

    entry_array = bytearray(num_entries * entry_size)
    entry_array[:len(p1)] = p1
    entry_array[entry_size:entry_size+len(p2)] = p2

    entry_crc = zlib.crc32(entry_array) & 0xFFFFFFFF

    # Primary GPT header at LBA 1
    primary_header = _gpt_header(
        my_lba=1, alt_lba=last_lba,
        first_usable=34, last_usable=last_lba - 33,
        disk_guid=disk_guid,
        partition_entry_lba=2,
        num_entries=num_entries, entry_size=entry_size,
        entry_array_crc32=entry_crc,
    )
    disk[512:512+len(primary_header)] = primary_header

    # Partition entry array starting at LBA 2
    disk[2*512:2*512+len(entry_array)] = entry_array

    # Backup partition entry array at last_lba - 32
    backup_array_lba = last_lba - 32
    disk[backup_array_lba*512:backup_array_lba*512+len(entry_array)] = entry_array

    # Backup GPT header at last_lba
    backup_header = _gpt_header(
        my_lba=last_lba, alt_lba=1,
        first_usable=34, last_usable=last_lba - 33,
        disk_guid=disk_guid,
        partition_entry_lba=backup_array_lba,
        num_entries=num_entries, entry_size=entry_size,
        entry_array_crc32=entry_crc,
    )
    disk[last_lba*512:last_lba*512+len(backup_header)] = backup_header

    path.write_bytes(bytes(disk))
    return path


def make_gpt_corrupted_primary(path: Optional[Path] = None, size_sectors: int = 2048) -> Path:
    """
    GPT image with corrupted primary header (first byte of signature overwritten).
    Backup header is intact — tests backup-header fallback logic.
    """
    if path is None:
        FIXTURE_DIR.mkdir(parents=True, exist_ok=True)
        path = FIXTURE_DIR / "gpt_corrupted_primary.img"

    disk = bytearray(make_gpt_image(size_sectors=size_sectors).read_bytes())
    # Corrupt primary GPT header signature at sector 1 offset 0
    disk[512] = 0xFF

    path.write_bytes(bytes(disk))
    return path


def make_4kn_image(path: Optional[Path] = None, size_sectors: int = 256) -> Path:
    """
    Synthetic 4Kn disk image (4096-byte sectors).
    Returns path to the created image.
    """
    if path is None:
        FIXTURE_DIR.mkdir(parents=True, exist_ok=True)
        path = FIXTURE_DIR / "4kn_test.img"

    sector_size = 4096
    disk = bytearray(size_sectors * sector_size)
    # Fill with a recognisable pattern
    for i in range(size_sectors):
        disk[i*sector_size] = i & 0xFF
    path.write_bytes(bytes(disk))
    return path


def make_ebr_image(path: Optional[Path] = None, size_sectors: int = 4096, loop: bool = False) -> Path:
    """
    MBR disk image with an extended partition containing an EBR chain (2 logical partitions).
    If loop=True, EBR 2 links back to EBR 1 to test cycle / infinite loop protection.
    """
    if path is None:
        FIXTURE_DIR.mkdir(parents=True, exist_ok=True)
        path = FIXTURE_DIR / ("mbr_ebr_loop.img" if loop else "mbr_ebr_valid.img")

    disk = bytearray(size_sectors * 512)

    # Primary Partition 1 at LBA 64, size 64 (FAT32)
    p1 = _mbr_entry(0x00, 0x0B, 64, 64)
    # Extended Partition (type 0x05) at LBA 200, size 2000
    ext_start = 200
    ext_size = 2000
    p_ext = _mbr_entry(0x00, 0x05, ext_start, ext_size)

    disk[446:446+16] = p1
    disk[462:462+16] = p_ext
    disk[510] = 0x55
    disk[511] = 0xAA

    # EBR 1 at LBA 200
    # Entry 1: Logical Partition 1 (starts at LBA 200 + 1 = 201, size 100)
    ebr1_p1 = _mbr_entry(0x00, 0x83, 1, 100)  # Linux logical partition
    # Entry 2: Link to next EBR (offset relative to extended partition start)
    # Next EBR at LBA 500 => relative offset from ext_start is 300
    ebr1_next = _mbr_entry(0x00, 0x05, 300, 500)

    ebr1_offset = ext_start * 512
    disk[ebr1_offset + 446 : ebr1_offset + 446 + 16] = ebr1_p1
    disk[ebr1_offset + 462 : ebr1_offset + 462 + 16] = ebr1_next
    disk[ebr1_offset + 510] = 0x55
    disk[ebr1_offset + 511] = 0xAA

    # EBR 2 at LBA 500
    ebr2_offset = 500 * 512
    # Entry 1: Logical Partition 2 (starts at LBA 500 + 1 = 501, size 150)
    ebr2_p1 = _mbr_entry(0x00, 0x07, 1, 150)  # NTFS logical partition
    if loop:
        # Loop back to EBR 1 (ext_start offset 0)
        ebr2_next = _mbr_entry(0x00, 0x05, 0, 500)
    else:
        ebr2_next = bytes(16)  # Terminate chain

    disk[ebr2_offset + 446 : ebr2_offset + 446 + 16] = ebr2_p1
    disk[ebr2_offset + 462 : ebr2_offset + 462 + 16] = ebr2_next
    disk[ebr2_offset + 510] = 0x55
    disk[ebr2_offset + 511] = 0xAA

    path.write_bytes(bytes(disk))
    return path


def make_overlapping_image(path: Optional[Path] = None, size_sectors: int = 2048) -> Path:
    """
    MBR disk image with overlapping partitions (Partition 1: 64..263; Partition 2: 150..449).
    """
    if path is None:
        FIXTURE_DIR.mkdir(parents=True, exist_ok=True)
        path = FIXTURE_DIR / "mbr_overlapping.img"

    disk = bytearray(size_sectors * 512)
    p1 = _mbr_entry(0x80, 0x07, 64, 200)   # LBA 64 to 263
    p2 = _mbr_entry(0x00, 0x83, 150, 300)  # LBA 150 to 449 (overlaps p1 by 114 sectors)
    disk[446:446+16] = p1
    disk[462:462+16] = p2
    disk[510] = 0x55
    disk[511] = 0xAA

    path.write_bytes(bytes(disk))
    return path


def make_hybrid_mbr_gpt_image(path: Optional[Path] = None, size_sectors: int = 2048) -> Path:
    """
    Hybrid MBR/GPT image containing valid GPT structures plus non-EE MBR partition entries.
    """
    if path is None:
        FIXTURE_DIR.mkdir(parents=True, exist_ok=True)
        path = FIXTURE_DIR / "hybrid_mbr_gpt.img"

    # Start with a valid GPT image
    disk = bytearray(make_gpt_image(size_sectors=size_sectors).read_bytes())

    # Add a real MBR partition entry in slot 2 of Sector 0
    # Slot 1 is protective 0xEE; Slot 2 is a hybrid FAT32 partition
    hybrid_part = _mbr_entry(0x00, 0x0C, 98, 300)
    disk[462:462+16] = hybrid_part

    path.write_bytes(bytes(disk))
    return path


def make_truncated_image(path: Optional[Path] = None, size_sectors: int = 500) -> Path:
    """
    MBR image where partition table specifies a range exceeding total media size.
    """
    if path is None:
        FIXTURE_DIR.mkdir(parents=True, exist_ok=True)
        path = FIXTURE_DIR / "truncated.img"

    disk = bytearray(size_sectors * 512)
    # Partition says it starts at 100 and has 1000 sectors (total 1100 > 500)
    p1 = _mbr_entry(0x00, 0x07, 100, 1000)
    disk[446:446+16] = p1
    disk[510] = 0x55
    disk[511] = 0xAA

    path.write_bytes(bytes(disk))
    return path


def make_zero_length_entry_image(path: Optional[Path] = None, size_sectors: int = 1024) -> Path:
    """
    MBR image where an entry has non-zero type but size_sectors == 0.
    """
    if path is None:
        FIXTURE_DIR.mkdir(parents=True, exist_ok=True)
        path = FIXTURE_DIR / "zero_length_entry.img"

    disk = bytearray(size_sectors * 512)
    p1 = _mbr_entry(0x00, 0x07, 100, 0)   # Type NTFS, 0 sectors
    p2 = _mbr_entry(0x00, 0x83, 200, 200) # Valid entry
    disk[446:446+16] = p1
    disk[462:462+16] = p2
    disk[510] = 0x55
    disk[511] = 0xAA

    path.write_bytes(bytes(disk))
    return path


if __name__ == "__main__":
    FIXTURE_DIR.mkdir(parents=True, exist_ok=True)
    for fn in (make_mbr_image, make_gpt_image, make_gpt_corrupted_primary, make_4kn_image):
        p = fn()
        print(f"Created: {p} ({p.stat().st_size} bytes)")

