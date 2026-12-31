"""
Filesystem detection engine: inspects boot sectors, superblocks, and headers
to identify filesystems on partitions or raw partitionless media.
"""

from typing import Tuple, Dict, Any
from src.core.media.base import ReadOnlyMedia


def detect_filesystem(
    media: ReadOnlyMedia,
    partition_offset: int = 0,
) -> Tuple[str, float, Dict[str, Any]]:
    """
    Detect the filesystem at a given byte offset.
    Returns (fs_type, confidence, metadata).
    """
    boot_sector = media.read_at(partition_offset, 512)
    if len(boot_sector) < 512:
        return "UNKNOWN", 0.0, {"reason": "Insufficient bytes for boot sector"}

    # 1. NTFS: OEM ID is "NTFS    " at offset 3
    if boot_sector[3:7] == b"NTFS":
        return "NTFS", 1.0, {"oem_id": boot_sector[3:11].decode("latin1", errors="replace").strip()}

    # 2. exFAT: OEM ID is "EXFAT   " at offset 3
    if boot_sector[3:11] == b"EXFAT   ":
        return "EXFAT", 1.0, {"oem_id": "EXFAT"}

    # 3. FAT family (FAT32, FAT16, FAT12)
    # Check boot signature 0x55AA at offset 510
    if boot_sector[510:512] == b"\x55\xAA":
        # FAT32 has "FAT32   " at offset 82
        if boot_sector[82:90] == b"FAT32   " or boot_sector[66:71] == b"FAT32":
            return "FAT32", 0.95, {"type": "FAT32"}

        # FAT16 / FAT12 has filesystem type string at offset 54
        fat_label = boot_sector[54:62].decode("latin1", errors="replace").strip()
        if "FAT16" in fat_label:
            return "FAT16", 0.95, {"type": "FAT16"}
        if "FAT12" in fat_label:
            return "FAT12", 0.95, {"type": "FAT12"}

        # Heuristic check for FAT based on BPB parameters
        bytes_per_sec = int.from_bytes(boot_sector[11:13], "little")
        sec_per_clus = boot_sector[13]
        if bytes_per_sec in (512, 1024, 2048, 4096) and sec_per_clus in (1, 2, 4, 8, 16, 32, 64, 128):
            return "FAT32", 0.70, {"heuristic": True}

    # 4. ext4 check: Superblock at offset 1024; magic 0xEF53 at offset 1080 (1024 + 56)
    sb = media.read_at(partition_offset + 1024, 1024)
    if len(sb) >= 60 and sb[56:58] == b"\x53\xEF":
        return "EXT4", 0.95, {"magic": "0xEF53"}

    # 5. APFS check: Container Superblock magic "NXSB" at offset 0
    if boot_sector[0:4] == b"NXSB":
        return "APFS", 0.95, {"magic": "NXSB"}

    return "UNKNOWN", 0.0, {}

