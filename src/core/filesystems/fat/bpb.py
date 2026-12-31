"""
BIOS Parameter Block (BPB) parser for FAT12, FAT16, FAT32, and exFAT.
Calculates cluster counts to accurately classify FAT variants per Microsoft spec.
"""

import struct
from typing import Optional, Dict, Any


class FatBpb:
    """
    Decodes FAT12/16/32/exFAT BPB parameters.
    """

    def __init__(self, boot_bytes: bytes):
        if len(boot_bytes) < 512:
            raise ValueError("FAT boot sector requires at least 512 bytes")

        self.raw = boot_bytes
        self.is_exfat = (boot_bytes[3:11] == b"EXFAT   ")

        if self.is_exfat:
            self._parse_exfat()
        else:
            self._parse_standard_fat()

    def _parse_standard_fat(self) -> None:
        b = self.raw
        self.bytes_per_sector = struct.unpack_from("<H", b, 11)[0] or 512
        self.sectors_per_cluster = b[13] or 8
        self.cluster_size = self.bytes_per_sector * self.sectors_per_cluster
        self.reserved_sectors = struct.unpack_from("<H", b, 14)[0]
        self.num_fats = b[16]
        self.root_entries_count = struct.unpack_from("<H", b, 17)[0]

        total_sec_16 = struct.unpack_from("<H", b, 19)[0]
        self.total_sectors = total_sec_16 if total_sec_16 != 0 else struct.unpack_from("<I", b, 32)[0]

        fat_size_16 = struct.unpack_from("<H", b, 22)[0]
        if fat_size_16 != 0:
            self.sectors_per_fat = fat_size_16
            self.root_cluster = 0  # FAT12/16 has fixed root directory area
        else:
            # FAT32
            self.sectors_per_fat = struct.unpack_from("<I", b, 36)[0]
            self.root_cluster = struct.unpack_from("<I", b, 44)[0]

        # Calculate FAT offsets
        self.fat_offset = self.reserved_sectors * self.bytes_per_sector
        self.root_dir_sectors = ((self.root_entries_count * 32) + (self.bytes_per_sector - 1)) // self.bytes_per_sector
        self.data_start_sector = self.reserved_sectors + (self.num_fats * self.sectors_per_fat) + self.root_dir_sectors
        self.data_start_offset = self.data_start_sector * self.bytes_per_sector

        # Calculate total data clusters to determine exact variant per MS spec
        data_sectors = self.total_sectors - self.data_start_sector
        self.total_clusters = data_sectors // self.sectors_per_cluster

        if self.total_clusters < 4085:
            self.fat_type = "FAT12"
        elif self.total_clusters < 65525:
            self.fat_type = "FAT16"
        else:
            self.fat_type = "FAT32"

    def _parse_exfat(self) -> None:
        b = self.raw
        self.fat_type = "EXFAT"
        sec_shift = b[108]
        clus_shift = b[109]

        self.bytes_per_sector = 1 << sec_shift if 9 <= sec_shift <= 12 else 512
        self.sectors_per_cluster = 1 << clus_shift
        self.cluster_size = self.bytes_per_sector * self.sectors_per_cluster

        self.fat_offset = struct.unpack_from("<I", b, 80)[0] * self.bytes_per_sector
        self.fat_length = struct.unpack_from("<I", b, 84)[0] * self.bytes_per_sector
        self.cluster_heap_offset = struct.unpack_from("<I", b, 88)[0] * self.bytes_per_sector
        self.total_clusters = struct.unpack_from("<I", b, 92)[0]
        self.root_cluster = struct.unpack_from("<I", b, 96)[0]
        self.data_start_offset = self.cluster_heap_offset

